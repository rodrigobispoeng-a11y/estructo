"""Prévia das linhas de chamada e das cotas durante o comando (pedido do Eng. Rodrigo, 13/12/2026): o 1º clique é a
ponta da seta, com osnap; depois, linha elástica e a caixa do texto onde ele vai ficar; nas cotas, depois dos pontos
medidos, a linha da cota presa ao mouse. Vale no modelador e em todos os editores de documento.

Oráculos à mão: 1 mm de papel a 1:50 = 0,05 m; patamar 2 mm + folga 1 mm = 0,15 m do ponto do texto até as letras
(as medidas do texto com chamada gravado, `tests/test_chamadas_planta.py`); a caixa da prévia tem 0,5 mm de folga em
volta das letras. A largura das letras é a da fonte Romans (`fonte_romans.largura_do_texto`), a mesma do desenho."""
from __future__ import annotations

import math
import time

import pytest
from PySide6.QtCore import Qt

from estructo.desenho import previa_chamada as pc
from estructo.desenho.fonte_romans import largura_do_texto

MM_50 = 0.05


def _caixa(p):
    xs, ys = [q[0] for q in p.caixa], [q[1] for q in p.caixa]
    return min(xs), min(ys), max(xs), max(ys)


def test_chamada_para_a_direita_poe_a_caixa_depois_do_patamar():
    p = pc.chamada((0.0, 0.0), (1.0, 0.5), "V12", 2.5, MM_50, alt_linha=1.6, base=1.3)
    cap = 2.5 * MM_50                                   # 0,125 m
    w = largura_do_texto("V12", cap)
    # letras de x = 1 + 0,15 = 1,15 até 1,15 + w; a caixa 0,5 mm (0,025 m) além
    x0, y0, x1, y1 = _caixa(p)
    assert (x0, x1) == pytest.approx((1.15 - 0.025, 1.15 + w + 0.025))
    # uma linha de 1,6 × 0,125 = 0,2 m de altura, centrada na altura do ponto (0,5)
    assert (y0, y1) == pytest.approx((0.5 - 0.1 - 0.025, 0.5 + 0.1 + 0.025))
    # a linha elástica: patamar (1,10; 0,5) → ponto do texto → fim na base da seta
    linha = p.linhas[0]
    assert linha[0] == pytest.approx((1.10, 0.5)) and linha[1] == pytest.approx((1.0, 0.5))
    d = math.hypot(1.0, 0.5)
    assert linha[2] == pytest.approx((2.5 * MM_50 / d, 0.5 * 2.5 * MM_50 / d))   # 2,5 mm de seta desde a ponta
    seta = p.linhas[1]
    assert seta[0] == pytest.approx((0.0, 0.0)) and seta[-1] == pytest.approx((0.0, 0.0))     # ponta na origem
    # as letras ficam dentro da caixa
    assert all(x0 <= x <= x1 and y0 <= y <= y1 for pl in p.texto for x, y in pl)


def test_chamada_para_a_esquerda_encosta_a_caixa_no_patamar():
    p = pc.chamada((0.0, 0.0), (-1.0, 0.0), "A\nBC", 2.5, MM_50, alt_linha=1.6, base=1.3)
    cap = 0.125
    w = max(largura_do_texto("A", cap), largura_do_texto("BC", cap))
    x0, y0, x1, y1 = _caixa(p)
    assert x1 == pytest.approx(-1.15 + 0.025) and x0 == pytest.approx(-1.15 - w - 0.025)
    assert (y1 - y0) == pytest.approx(2 * 1.6 * cap + 0.05)   # duas linhas
    assert p.linhas[0][0] == pytest.approx((-1.10, 0.0))


def test_tag_centra_a_caixa_no_cursor_e_a_linha_sai_da_borda():
    p = pc.chamada((0.0, 0.0), (2.0, 0.0), "P1", 2.5, MM_50, tipo="Tag", margem_mm=1.5, alt_linha=1.6, base=1.3)
    w = largura_do_texto("P1", 0.125)
    x0, y0, x1, y1 = _caixa(p)
    assert ((x0 + x1) / 2, (y0 + y1) / 2) == pytest.approx((2.0, 0.0))
    # meia largura = w/2 + margem 1,5 mm (0,075) + folga 0,5 mm (0,025)
    assert x1 - 2.0 == pytest.approx(w / 2 + 0.075 + 0.025)
    # a linha começa na borda da forma (sem a folga da prévia) e termina na base da seta
    assert p.linhas[0][0] == pytest.approx((2.0 - w / 2 - 0.075, 0.0))
    assert p.linhas[0][1] == pytest.approx((0.125, 0.0))


def test_ponta_e_cursor_juntos_so_mostram_a_ponta():
    p = pc.chamada((1.0, 1.0), (1.0, 1.0), "X", 2.5, MM_50)
    assert not p.caixa and not p.texto and p.linhas


def test_texto_vazio_mostra_a_caixa_de_uma_palavra():
    p = pc.chamada((0.0, 0.0), (1.0, 0.0), "", 2.5, MM_50)
    x0, _y0, x1, _y1 = _caixa(p)
    assert x1 - x0 == pytest.approx(largura_do_texto(pc.TEXTO_VAZIO, 0.125) + 0.05)


def test_texto_da_cota_girado_no_ponto_do_texto():
    from estructo.desenho import cotas as ct
    g = ct.GeometriaCota(1.0, "100", (2.0, 1.0), 90.0)
    tracos = pc.texto_da_cota(g, 2.0, MM_50, alt_linha=1.6, base=1.3)
    xs = [x for pl in tracos for x, _y in pl]
    ys = [y for pl in tracos for _x, y in pl]
    w = largura_do_texto("100", 0.1)
    # girado 90°: a largura vai em y, centrada em 1,0; as letras ficam à esquerda da linha (x < 2,0)
    assert (min(ys) + max(ys)) / 2 == pytest.approx(1.0, abs=w * 0.06)
    # os traços cabem na largura de avanço da fonte (ela inclui o espaço lateral das letras)
    assert 0.8 * w <= max(ys) - min(ys) <= w and min(ys) >= 1.0 - w / 2 - 1e-9 and max(ys) <= 1.0 + w / 2 + 1e-9
    assert max(xs) <= 2.0 + 1e-9


def test_conta_da_previa_cabe_em_um_quadro():
    textos = ["V12 15/50", "10 N1 ø 12.5 C=380\n20 ø 6.3 C/15"]
    t0 = time.perf_counter()
    for k in range(200):
        pc.chamada((0.0, 0.0), (1.0 + k * 0.01, 0.5), textos[k % 2], 2.5, MM_50)
    assert (time.perf_counter() - t0) / 200 < 0.004


# --- modelador --------------------------------------------------------------------------------------------------------
def _planta(qtbot):
    from tests.test_cortes_edicao import _janela
    janela, planta, ed, tipo = _janela(qtbot)
    planta.definir_escala(50)
    return janela, planta, ed, tipo


def _fechar(janela):
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def _mover(planta, x, y):
    planta.ponto_cursor = (x, y)
    planta._atualizar_marcador()


def test_modelador_pede_o_texto_antes_e_a_caixa_cai_onde_o_texto_fica(qtbot):
    janela, planta, _ed, tipo = _planta(qtbot)
    pedidos = []
    janela.perguntar_chamada = lambda t: pedidos.append(t) or ("Viga invertida\nver corte", "Seta cheia", "Círculo")
    janela.registro.executar("desenho.chamada")
    assert pedidos == ["Chamada"]                      # antes do 1º clique
    planta.ponto_escolhido((1.0, 1.0))
    _mover(planta, 3.0, 2.0)
    assert planta.previa_chamada.isVisible() and planta.previa_caixa.isVisible()
    caixa = planta.previa_caixa.path().boundingRect()
    t0 = time.perf_counter()
    for k in range(30):
        _mover(planta, 3.0 + k * 0.01, 2.0)
    assert (time.perf_counter() - t0) / 30 < 0.016       # < 16 ms por movimento do mouse
    _mover(planta, 3.0, 2.0)
    planta.ponto_escolhido((3.0, 2.0))
    assert pedidos == ["Chamada"]                      # não pergunta de novo
    d = tipo.desenhos[-1]
    assert (d.tipo, d.texto) == ("Chamada", "Viga invertida\nver corte")
    texto = next(i for i in planta.itens_desenho[d.id] if hasattr(i, "text"))
    r = texto.sceneBoundingRect()
    # a caixa da prévia envolve o texto gravado com 0,5 mm (0,025 m) de folga
    assert caixa.left() == pytest.approx(r.left() - 0.025, abs=1e-6)
    assert caixa.right() == pytest.approx(r.right() + 0.025, abs=1e-6)
    assert caixa.top() == pytest.approx(r.top() - 0.025, abs=1e-6)
    assert caixa.bottom() == pytest.approx(r.bottom() + 0.025, abs=1e-6)
    assert not planta.previa_chamada.isVisible() and not planta.previa_caixa.isVisible()
    _fechar(janela)


def test_modelador_ponta_da_chamada_captura_o_mais_proximo(qtbot):
    janela, planta, _ed, _tipo = _planta(qtbot)
    janela.perguntar_chamada = lambda t: ("A", "Seta cheia", "Círculo")
    janela.registro.executar("desenho.chamada")
    capturados = []
    original = planta.capturar
    planta.capturar = lambda cursor, refs, base=None, ativos=None: capturados.append(set(ativos or ())) or original(
        cursor, refs, base, ativos)
    planta._resolver_sem_restricao(None, (0.0, 0.0))
    assert "Mais próximo" in capturados[-1]
    planta.ponto_escolhido((0.0, 0.0))
    planta._resolver_sem_restricao(None, (1.0, 1.0))
    assert capturados[-1] == set(planta.snaps_ativos())   # o lugar do texto segue só os osnaps ligados
    _fechar(janela)


def test_modelador_cota_mostra_o_numero_presa_ao_mouse(qtbot):
    janela, planta, _ed, _tipo = _planta(qtbot)
    janela.registro.executar("desenho.cota_linear")
    planta.ponto_escolhido((0.0, 0.0))
    planta.ponto_escolhido((4.0, 0.0))
    _mover(planta, 2.0, 1.0)
    assert planta.previa.isVisible()                   # a linha da cota (como antes)
    assert planta.previa_chamada.isVisible()           # e o número da medida
    r = planta.previa_chamada.path().boundingRect()
    assert r.center().x() == pytest.approx(2.0, abs=0.01) and r.bottom() > 1.0
    _fechar(janela)


# --- editores de documento --------------------------------------------------------------------------------------------
def _vista(qtbot):
    from estructo.desenho import documento as dd
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    doc = dd.DocumentoDesenho(niveis=[dd.NivelDesenho(9, "Geral")])
    v = VistaDocumento(doc)
    qtbot.addWidget(v)
    v.resize(800, 600)
    v.show()
    qtbot.waitExposed(v)
    v._aplicar_escala(100.0)
    v._mover_centro(2.0, 2.0)
    return v


def _itens(v):
    return [i.path() for i in v._itens_previa]


def test_editor_texto_com_chamada_mostra_a_caixa_no_cursor(qtbot):
    v = _vista(qtbot)
    assert v.iniciar_ferramenta("Texto com chamada", texto="N1", altura_texto=2.5)
    v.clicar_ponto((1.0, 1.0))
    t0 = time.perf_counter()
    for k in range(30):
        v._mostrar_previa((3.0 + k * 0.01, 2.0))
    assert (time.perf_counter() - t0) / 30 < 0.016
    v._mostrar_previa((3.0, 2.0))
    caminhos = _itens(v)
    # traço contínuo, caixa tracejada e a seta cheia (sem a polilinha antiga)
    assert len(caminhos) == 3 and v._itens_previa[2].brush().style() != Qt.BrushStyle.NoBrush
    assert v._itens_previa[1].pen().style() == Qt.PenStyle.DashLine
    mm = v.doc.escala / 1000.0
    caixa = caminhos[1].boundingRect()
    assert caixa.left() == pytest.approx(3.0 + 3 * mm - 0.5 * mm, abs=1e-6)
    v.clicar_ponto((3.0, 2.0))
    d = v.doc.objetos[-1].anotacao
    assert (d.tipo, d.texto, tuple(d.pontos[0])) == ("Chamada", "N1", (1.0, 1.0))


def test_editor_cota_linear_mostra_a_linha_presa_ao_mouse(qtbot):
    v = _vista(qtbot)
    assert v.iniciar_ferramenta("Cota linear")
    v.clicar_ponto((0.0, 0.0))
    v._mostrar_previa((2.0, 0.0))
    assert len(_itens(v)) == 1                         # antes do 2º ponto: a linha elástica
    v.clicar_ponto((4.0, 0.0))
    v._mostrar_previa((2.0, 1.0))
    caminhos = _itens(v)
    r = caminhos[0].boundingRect()
    # a linha da cota de 0 a 4 na altura do cursor (y = 1), com o número em cima
    assert r.left() <= 0.0 + 1e-6 and r.right() >= 4.0 - 1e-6 and r.bottom() > 1.0
    v.clicar_ponto((2.0, 1.0))
    assert v.doc.objetos[-1].anotacao.tipo == "Cota linear"


def test_editor_tag_do_ferro_mostra_a_descricao_presa_ao_cursor(qtbot):
    from estructo.desenho import documento as dd
    from estructo.desenho.ferro_desenho import Ferro
    v = _vista(qtbot)
    v.doc.objetos = [dd.ObjetoDesenho(9, ferro=Ferro(pontos=[(0.0, 2.0), (3.0, 2.0)], bitola=10, marca=1), id="F1")]
    from estructo.desenho import ferramentas_documento as fd
    f = fd.nova("Tag do ferro")
    f.clicar(v.doc, [], (1.0, 2.0))
    d = f.desenho_da_previa(v.doc, (2.0, 3.0))
    assert d is not None and "N1" in d.texto and tuple(d.pontos[1]) == (2.0, 3.0)
    assert f.previa((2.0, 3.0)) == []                   # a linha simples sai: a vista desenha a chamada inteira
