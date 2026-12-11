"""Fluidez da interface (pedido do Eng. Rodrigo, 04/12/2026: «até pra dar zoom e arrastar a tela, a lentidão torna
inoperável»), na folha de fôrmas e na abertura do projeto.

1. Triangulação das lajes com furos (malha 3D, abrir o projeto): a ponte até o furo passou a testar os pares do mais
   curto para o mais longo. Oráculo: a varredura completa original (todos os pares; o de menor distância que passa
   nos testes, no empate o primeiro), copiada aqui; o resultado tem de ser idêntico (mesmos pontos e triângulos).
2. A linha de nível pontilhada do corte esquemático (DOT a 0,02, em metros) levada a mm: a escala do tipo de linha
   acompanha (0,02 × 1000 = 20). Antes ficava 0,02 e cada linha virava ~29 mil pontos.
3. A tela da folha: uma linha tracejada vira UM item do Qt (antes um por traço). Conta à mão: linha de 1000 mm,
   tracejado 5 + 5 mm → 100 traços; o grupo tem 1 caminho com 100 subcaminhos.
"""
from __future__ import annotations

import random

import pytest

from estructo.geometria import triangulacao as tr


def _ponte_varredura_completa(anel, furo, pts, arestas):
    """A busca original (até 03/12/2026), sem atalho: todos os pares furo × anel."""
    melhor = None
    for i in furo:
        for pos, j in enumerate(anel):
            a, b = pts[i], pts[j]
            d = (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2
            if melhor is not None and d >= melhor[0]:
                continue
            if any(tr._cruzam_propriamente(a, b, pts[u], pts[v]) for u, v in arestas):
                continue
            if any(tr._no_meio(pts[m], a, b) for m in range(len(pts)) if m not in (i, j)):
                continue
            ant, prox = pts[anel[pos - 1]], pts[anel[(pos + 1) % len(anel)]]
            if tr._cruz(ant, b, prox) >= 0:
                dentro = tr._cruz(b, prox, a) >= -tr.EPS and tr._cruz(ant, b, a) >= -tr.EPS
            else:
                dentro = not (tr._cruz(b, prox, a) < -tr.EPS and tr._cruz(ant, b, a) < -tr.EPS)
            if dentro:
                melhor = (d, i, pos)
    if melhor is None:
        raise ValueError("furo sem ponte visível até o contorno")
    _, i, pos = melhor
    k = furo.index(i)
    volta = furo[k:] + furo[:k] + [i]
    return anel[:pos + 1] + volta + anel[pos:], (i, anel[pos])


def _casos():
    rnd = random.Random(4122026)
    casos = [([(0, 0), (6, 0), (6, 5), (0, 5)], [[(1, 1), (2, 1), (2, 2), (1, 2)], [(4, 1), (4.5, 1), (4.5, 3), (4, 3)]]),
             # L com furo e furos alinhados (empates de distância)
             ([(0, 0), (8, 0), (8, 3), (3, 3), (3, 8), (0, 8)], [[(1, 1), (2, 1), (2, 2), (1, 2)],
                                                                   [(5, 1), (6, 1), (6, 2), (5, 2)]])]
    for _ in range(250):
        w, h = rnd.choice([5, 8, 12.5]), rnd.choice([4, 6, 10])
        contorno = [(0, 0), (w, 0), (w, h), (0, h)]
        if rnd.random() < 0.5:
            contorno.reverse()
        furos = []
        for _ in range(rnd.randint(1, 6)):
            x, y = round(rnd.uniform(0.5, w - 2), 1), round(rnd.uniform(0.5, h - 2), 1)
            r = (x, y, x + round(rnd.uniform(0.2, 1.5), 1), y + round(rnd.uniform(0.2, 1.5), 1))
            if r[2] < w and r[3] < h and all(r[2] < q[0] or q[2] < r[0] or r[3] < q[1] or q[3] < r[1] for q in furos):
                furos.append(r)
        casos.append((contorno, [[(a, b), (c, b), (c, d), (a, d)] for a, b, c, d in furos]))
    return casos


def _triangular(contorno, furos):
    try:
        return tr.triangular(contorno, furos)
    except ValueError as erro:          # o erro também tem de ser o mesmo
        return ("erro", str(erro))


def test_ponte_igual_a_varredura_completa(monkeypatch):
    casos = _casos()
    novos = [_triangular(c, f) for c, f in casos]
    assert sum(1 for n in novos if n[0] != "erro") > 200
    # IU.F27 (11/12/2026): a ponte nova recebe também as coordenadas e as arestas em vetor; o oráculo usa só as listas
    monkeypatch.setattr(tr, "_ponte", lambda anel, furo, pts, arestas, *_vetor: _ponte_varredura_completa(
        anel, furo, pts, arestas))
    for (contorno, furos), novo in zip(casos, novos):
        assert _triangular(contorno, furos) == novo


def test_em_mm_leva_a_escala_do_tipo_de_linha():
    import ezdxf

    from estructo.desenho import planta_folha as plf
    doc = ezdxf.new("R2018", setup=True)
    msp = doc.modelspace()
    pontilhada = msp.add_line((0, 0), (10, 0), dxfattribs={"linetype": "DOT", "ltscale": 0.02})
    cheia = msp.add_line((0, 1), (10, 1))
    plf.em_mm(doc, 1000.0)
    assert pontilhada.dxf.ltscale == pytest.approx(20.0)
    assert not cheia.dxf.hasattr("ltscale")
    assert pontilhada.dxf.end.x == pytest.approx(10000.0)


def test_linha_tracejada_vira_um_item_na_tela(qapp):
    import ezdxf
    from PySide6.QtWidgets import QGraphicsPathItem

    from estructo_ui.folha import desenho_vista as dv
    doc = ezdxf.new("R2018", setup=True)
    doc.linetypes.add("TRACO5", pattern=[10.0, 5.0, -5.0], description="5 cheio, 5 vazio")
    doc.modelspace().add_line((0, 0), (1000, 0), dxfattribs={"linetype": "TRACO5"})

    class Doc:
        id, revisao, objetos, aplicacao = "d", 0, (), {}
    original = dv.dxf_da_vista
    dv.dxf_da_vista = lambda *a, **k: doc
    try:
        grupo = dv.grupo_do_documento(Doc())
    finally:
        dv.dxf_da_vista = original
    filhos = grupo.childItems()
    assert len(filhos) == 1 and isinstance(filhos[0], QGraphicsPathItem)
    subcaminhos = filhos[0].path().toSubpathPolygons()
    assert len(subcaminhos) == 100
    assert sum(abs(p.last().x() - p.first().x()) for p in subcaminhos) == pytest.approx(500.0, abs=1e-6)


def test_linha_de_nivel_do_corte_tracejada_na_altura_do_texto(qapp):
    """Pedido de 04/12/2026 («deixe as linhas tracejadas, como na referência»): as linhas de nível do corte saem com o
    tipo NIVEL (traço 0,8 e vão 0,8) e a escala do tipo de linha igual à altura dos textos do corte; levadas a mm, a
    escala acompanha (× 1000). Edifício de dois pavimentos montado à mão."""
    from estructo.desenho import planta_folha as plf
    from estructo.modelo import Edificio, Pavimento
    from estructo_ui import corte_esquematico as ce
    e = Edificio(nome="E")
    e.pavimentos = [Pavimento(nome="Térreo", cota=0.0), Pavimento(nome="Cobertura", cota=3.0)]
    dxf = ce.exportar_dxf(e, None)
    nivel = [x for x in dxf.modelspace().query("LINE") if x.dxf.get("linetype") == ce.TIPO_LINHA_NIVEL]
    assert nivel
    altura_texto = min(t.dxf.height for t in dxf.modelspace().query("TEXT"))
    assert all(x.dxf.ltscale == pytest.approx(altura_texto, rel=0.35) for x in nivel)
    assert [t for t in dxf.linetypes if t.dxf.name == ce.TIPO_LINHA_NIVEL]
    antes = nivel[0].dxf.ltscale
    plf.em_mm(dxf, 1000.0)
    assert nivel[0].dxf.ltscale == pytest.approx(antes * 1000.0)
