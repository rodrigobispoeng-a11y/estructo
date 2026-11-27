"""Editor do pilar, pedidos do Eng. Rodrigo de 26/11/2026: a faixa arrastada não leva o texto dos estribos da
fundação; apagar a armadura longitudinal do lance leva os estribos, as faixas e os grampos dele. Oráculos à mão."""
from __future__ import annotations

import pytest

from estructo.desenho import comandos_documento as cd


def _doc(modelo):
    from estructo.aplicacoes import pilar_detalhe as pdt

    from test_fatia_pilar_3 import _armar, _lances
    return pdt.documentos("P1", _lances(), _armar(), nivel_base="Fundação", cobrimento=0.03,
                          embutimento_arranque=0.57, modelo=getattr(pdt, modelo))[0]


def _textos(doc):
    return {o.id: (o.anotacao.texto, tuple(round(v, 4) for v in o.anotacao.pontos[0])) for o in doc.objetos
            if o.anotacao is not None and o.anotacao.tipo == "Texto" and o.anotacao.pontos}


def _y(o):
    pts = (o.primitiva or o.anotacao).pontos if (o.primitiva or o.anotacao) is not None else o.ferro.pontos
    ys = [float(p[1]) for p in pts]
    return (min(ys) + max(ys)) / 2


# --- faixa arrastada ---------------------------------------------------------------------------------------------
def test_faixa_encurtada_nao_leva_o_texto_da_fundacao():
    # P1 Lance 1: faixa N4 de −0,57 a 3,00 (44 = 4 na fundação + 40 no lance), C/12. O topo desce 0,60: no lance
    # ficam 40 − 0,60/0,12 = 35; o texto da fundação («4», abaixo do nível 0) fica onde está; o do lance desce
    # 0,30 (o meio do trecho do lance, de 1,50 para 1,20)
    doc = _doc("MODELO_LANCE")
    o = next(x for x in doc.objetos if x.ferro is not None and x.ferro.faixa is not None and x.ferro.tipo == "estribo")
    assert o.ferro.faixa[3] == 44 and min(p[1] for p in o.ferro.faixa[:2]) == pytest.approx(-0.57)
    antes = _textos(doc)
    n = len(o.ferro.pontos)
    k = n if o.ferro.faixa[0][1] > o.ferro.faixa[1][1] else n + 1
    topo = max(o.ferro.faixa[:2], key=lambda p: p[1])
    cd.aplicar(doc, cd.mover_vertice(doc, o.id, k, (topo[0], topo[1] - 0.6), alinhado=True))
    depois = _textos(doc)
    fundacao = [k for k, (t, p) in antes.items() if p[1] < 0.0 and abs(p[0] - topo[0]) < 0.2]
    assert sorted(antes[k][0] for k in fundacao) == ["4", "C/12", "N4", "ø 5"]
    assert all(depois[k] == antes[k] for k in fundacao)
    (q,) = [k for k, (t, p) in antes.items() if t == "40" and abs(p[0] - topo[0]) < 0.2]
    assert depois[q][0] == "35"
    # (a 2 mm: a largura de «35» e de «40» na Romans não é a mesma, e a linha se centra pela largura)
    assert depois[q][1][1] == pytest.approx(antes[q][1][1] - 0.30, abs=0.005)


# --- apagar a longitudinal do lance -------------------------------------------------------------------------------
def _longitudinais(doc, ate=None):
    return [o for o in doc.objetos if o.ferro is not None and not o.ferro.faixa and o.ferro.uso == "longitudinal"
            and o.ferro.marca != 1 and (ate is None or min(p[1] for p in o.ferro.pontos) < ate)]


def test_apagar_toda_a_longitudinal_do_lance_leva_estribos_e_grampos():
    doc = _doc("MODELO_LANCE")
    barras = _longitudinais(doc)                         # N2 e N3; o N1 (arranque) fica e não segura os estribos
    assert sorted(o.ferro.marca for o in barras) == [2, 3]
    saem = {e.id for e in cd.apagar_conjunto(doc, [o.id for o in barras]).apagados}
    estribos = [o for o in doc.objetos if o.ferro is not None and o.ferro.uso == "estribo"]
    assert len(estribos) == 2 and all(o.id in saem for o in estribos)   # faixa N4 (estribo) e N5 (grampo)
    assert all(o.id in saem for o in doc.objetos if cd.chaves_do_conjunto(o) & {"N4", "N5"})
    arranque = next(o for o in doc.objetos if o.ferro is not None and o.ferro.marca == 1)
    assert arranque.id not in saem


def test_apagar_parte_da_longitudinal_mantem_os_estribos():
    doc = _doc("MODELO_LANCE")
    n3 = next(o for o in _longitudinais(doc) if o.ferro.marca == 3)
    saem = {e.id for e in cd.apagar_conjunto(doc, [n3.id]).apagados}
    assert not any(o.id in saem for o in doc.objetos if o.ferro is not None and o.ferro.uso == "estribo")


def test_prumada_apagar_a_longitudinal_do_terreo_leva_so_os_estribos_dele():
    doc = _doc("MODELO_PRUMADA")
    barras = _longitudinais(doc, ate=1.0)                # N4 e N5 do térreo
    assert sorted(o.ferro.marca for o in barras) == [4, 5]
    saem = {e.id for e in cd.apagar_conjunto(doc, [o.id for o in barras]).apagados}
    faixas = [o for o in doc.objetos if o.ferro is not None and o.ferro.faixa is not None]
    assert {(o.ferro.marca, round(min(p[1] for p in o.ferro.faixa[:2]), 2)) for o in faixas if o.id in saem} == \
        {(2, -0.57), (3, 0.0)}
    assert all(_y(o) < 3.0 for o in doc.objetos if o.id in saem)       # nada dos lances de cima


def test_faixa_encurtada_leva_o_topo_do_grampo_e_o_croqui_dele():
    # o grampo N5 (0,00 a 3,00, 40) tem só o topo comum com a faixa do estribo (−0,57 a 3,00): o topo desce 0,60 junto
    # e ficam 35; o croqui «2x40» vira «2x35»
    doc = _doc("MODELO_LANCE")
    o = next(x for x in doc.objetos if x.ferro is not None and x.ferro.faixa is not None and x.ferro.tipo == "estribo")
    g = next(x for x in doc.objetos if x.ferro is not None and x.ferro.faixa is not None and x.ferro.tipo == "grampo")
    assert g.ferro.faixa[3] == 40
    assert any(t == "2x40" for t, _p in _textos(doc).values())
    n = len(o.ferro.pontos)
    k = n if o.ferro.faixa[0][1] > o.ferro.faixa[1][1] else n + 1
    topo = max(o.ferro.faixa[:2], key=lambda p: p[1])
    cd.aplicar(doc, cd.mover_vertice(doc, o.id, k, (topo[0], topo[1] - 0.6), alinhado=True))
    g = next(x for x in doc.objetos if x.id == g.id)
    assert sorted(round(p[1], 6) for p in g.ferro.faixa[:2]) == [0.0, 2.4] and g.ferro.faixa[3] == 35
    textos = [t for t, _p in _textos(doc).values()]
    assert "2x35" in textos and "2x40" not in textos


# --- prévia do grip na viga (26/11/2026: «ao mover a ponta de um ferro no editor de vigas, a janela trava») ---------
def test_cota_da_ponta_acompanha_sem_refazer_os_tiques_a_cada_objeto(monkeypatch):
    # a cada movimento do mouse a prévia refaz a cota da ponta: os tiques da face (`todas`) eram procurados de novo
    # para cada objeto do documento (n² no tamanho do detalhe; 3,6 s por movimento num detalhe de 2 774 objetos)
    from estructo.desenho import pecas_do_ferro as pf

    from test_ferro_inteligente_24_11 import _doc_cota, _linha
    doc = _doc_cota()
    doc.objetos += [_linha((10.0 + i, 5.0), (10.5 + i, 5.0)) for i in range(200)]     # desenho alheio à cota
    chamadas = []
    original = pf.CotaDaPonta.todas
    monkeypatch.setattr(pf.CotaDaPonta, "todas", lambda self, d: chamadas.append(1) or original(self, d))
    dif = cd.mover_vertice(doc, "F", 1, (2.5, 0.0))
    assert len(chamadas) <= 2
    cd.aplicar(doc, dif)
    assert next(x for x in doc.objetos if x.id == "V").anotacao.texto == "150"


# --- grip do meio: a barra anda só para fora do gabarito -----------------------------------------------------------
def test_grip_do_meio_leva_a_barra_do_pilar_so_na_horizontal_com_o_texto():
    from estructo.desenho import ferro_desenho as fdz
    doc = _doc("MODELO_LANCE")
    n2 = next(o for o in _longitudinais(doc) if o.ferro.marca == 2)
    pts = fdz.pontos_do_grip(n2.ferro)
    k = len(n2.ferro.pontos)
    assert len(pts) == k + 1 and tuple(pts[k]) == pytest.approx(tuple(fdz.meio_do_corpo(n2.ferro)))
    textos = {o.id: o.anotacao.pontos[0] for o in doc.objetos if o.anotacao is not None and o.anotacao.pontos
              and "N2" in (o.conjunto or "") and abs(o.anotacao.pontos[0][0] - n2.ferro.pontos[0][0]) < 0.2}
    antes = list(n2.ferro.pontos)
    m = pts[k]
    dif = cd.mover_vertice(doc, n2.id, k, (m[0] + 0.30, m[1] + 0.50), alinhado=True)   # o mouse sobe também
    cd.aplicar(doc, dif)
    depois = next(o for o in doc.objetos if o.id == n2.id).ferro.pontos
    assert [c for p in depois for c in p] == pytest.approx([c for x, y in antes for c in (x + 0.30, y)])     # só na horizontal
    novos = {o.id: o.anotacao.pontos[0] for o in doc.objetos if o.id in textos}
    assert textos and all(novos[k2] == pytest.approx((textos[k2][0] + 0.30, textos[k2][1])) for k2 in textos)
    # o ○ da chamada «○ 6 N2» anda junto; o da seção fica
    circ = [o for o in doc.objetos if o.primitiva is not None and o.primitiva.tipo == "Círculo"
            and "N2" in (o.conjunto or "")]
    assert any(abs(o.primitiva.pontos[0][0] - (antes[0][0] + 0.30)) < 0.2 for o in circ)


def test_grip_do_meio_leva_a_barra_da_viga_so_na_vertical():  # noqa: D103
    from estructo.desenho import ferro_desenho as fdz
    from estructo.desenho import documento as dd
    from estructo.desenho.ferro_desenho import Ferro
    f = Ferro(pontos=[(0.0, 0.0), (4.0, 0.0)], bitola=16.0, marca=1)
    doc = dd.DocumentoDesenho(tipo="armadura_viga", escala=50, objetos=[dd.ObjetoDesenho(220, ferro=f, id="F")],
                               niveis=[dd.NivelDesenho(220, "Armaduras")])
    cd.aplicar(doc, cd.mover_vertice(doc, "F", 2, (2.7, -0.25), alinhado=True))
    assert [c for p in doc.objetos[0].ferro.pontos for c in p] == pytest.approx([0.0, -0.25, 4.0, -0.25])
    assert len(fdz.pontos_do_grip(Ferro(pontos=[(0, 0), (1, 0), (1, 1), (0, 1)], fechada=True, tipo="estribo",
                                        uso="estribo"))) == 4                              # estribo: sem o grip
