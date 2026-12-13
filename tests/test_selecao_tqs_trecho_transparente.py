"""Pedido do Eng. Rodrigo (13/12/2026), a partir da rodada no Modelador do TQS V26 (12/12/2026):
1. a laje só se pré-seleciona e se escolhe pelo título (o miolo não brilha nem escolhe);
2. o título da viga escolhe a viga inteira; a face (ou a seção escrita) de um vão escolhe só aquele trecho, que o painel
   altera sozinho (comando de domínio `trechos_viga.alterar_trecho_viga`);
3. comandos transparentes (F8 janela, Shift+F8 total, Ctrl+F8 anterior, Alt+F8 deslocar, F11 afastar 0,5×) rodam no
   meio de um comando sem mexer nele.

Oráculos à mão: a viga V2 do Tipo do edifício de exemplo vai de (xa; 5) a (xb; 5); com o ponto do meio no eixo ela tem
dois trechos, e o ponto a 3/4 do comprimento fica no segundo (índice 1). F11: a escala cai para a metade e o centro fica.
Alt+F8 de (1; 1) a (3; 2): o centro anda (−2; −1).
"""
import pytest
from PySide6.QtCore import QPointF, Qt

from tests.test_lancamento import janela_planta  # noqa: F401  (fixture: Tipo do exemplo)


def _pixel(v, x, y) -> QPointF:
    return QPointF(v.canvas.mapFromScene(x, y))


def _clicar(planta, x, y, qtbot):
    """Clique de verdade no viewport (pressiona e solta), como o do mouse."""
    with qtbot.waitSignal(planta.elementoClicado) as sinal:
        qtbot.mouseClick(planta.canvas.viewport(), Qt.MouseButton.LeftButton, pos=_pixel(planta, x, y).toPoint())
    return sinal.args


def test_face_do_vao_escolhe_so_o_vao_e_o_painel_altera_so_ele(janela_planta, qtbot):  # noqa: F811
    """Correção do Eng. Rodrigo (13/12/2026): o clique pegava mais de um vão. A V2 é reta de (0; 5) a (14; 5) pelos
    pilares P5, P6 (4,5), P7 (9,5) e P8: três vãos; (7; 5) é o 2º, só de 4,5 a 9,5 m."""
    janela, planta, ed, tipo = janela_planta
    janela.show()
    v2 = next(v for v in tipo.vigas if v.nome == "V2")
    planta.mover_cursor(_pixel(planta, 7.0, 5.0))       # o brilho é só o do vão
    assert planta.brilho_id == v2.id and planta.brilho_trecho == 1
    caixa = planta.brilho.path().boundingRect()
    assert caixa.left() >= 4.5 - 1e-6 and caixa.right() <= 9.5 + 1e-6
    assert _clicar(planta, 7.0, 5.0, qtbot) == [v2.id, False]
    assert planta.trecho_escolhido == (v2.id, 1) and planta.realce_trecho.isVisible()
    caixa = planta.realce_trecho.path().boundingRect()
    assert caixa.left() >= 4.5 - 1e-6 and caixa.right() <= 9.5 + 1e-6 and caixa.width() > 4.0
    assert planta.selecao == {v2.id}
    assert "vão 2" in janela.inspector.titulo.text()
    janela._aplicar_propriedades({"h": 0.40})
    assert [tuple(p) for p in v2.pontos] == [(0.0, 5.0), (4.5, 5.0), (9.5, 5.0), (14.0, 5.0)]
    assert v2.secoes_trecho == [{"trecho": 1, "b": v2.b, "h": 0.40}]
    assert v2.h != 0.40                                 # a viga inteira e os outros vãos não mudaram
    janela.pilha_desfazer.undo()
    assert v2.secoes_trecho == [] and len(v2.pontos) == 2
    # o título escolhe a viga inteira (o painel da viga, sem vão)
    titulo = planta.rotulos[v2.id].sceneBoundingRect().center()
    _clicar(planta, titulo.x(), titulo.y(), qtbot)
    assert planta.trecho_escolhido is None and not planta.realce_trecho.isVisible()
    assert "vão" not in janela.inspector.titulo.text()


def test_laje_so_pelo_titulo(janela_planta):  # noqa: F811
    janela, planta, _ed, tipo = janela_planta
    janela.show()
    laje = next(f for f in planta.figuras if f.tipo == "Laje" and f.camada == "ativo")
    xs = [p[0] for p in laje.contornos[0]]
    ys = [p[1] for p in laje.contornos[0]]
    planta.enquadrar(margem=0.0, caixa=(min(xs), min(ys), max(xs), max(ys)))   # a laje enche a tela
    longe = _pixel(planta, laje.posicao_rotulo[0] + 1.0, laje.posicao_rotulo[1] + 1.0)
    assert planta.elemento_em(longe) != laje.elemento_id
    planta.mover_cursor(longe)
    assert planta.brilho_id != laje.elemento_id
    titulo = planta.rotulos[laje.elemento_id].sceneBoundingRect().center()
    assert planta.elemento_em(planta.canvas.mapFromScene(titulo)) == laje.elemento_id
    planta.mover_cursor(QPointF(planta.canvas.mapFromScene(titulo)))
    assert planta.brilho_id == "titulo:" + laje.elemento_id


def test_transparentes_no_meio_do_comando(janela_planta, qtbot):  # noqa: F811
    janela, planta, _ed, _tipo = janela_planta
    janela.show()
    planta.botao_medir.setChecked(True)
    planta.ponto_escolhido((1.0, 1.0))
    assert planta.comando is not None and planta.base == (1.0, 1.0)
    comando = planta.comando
    escala, centro = planta.estado_da_vista()
    # F11: afastar 0,5×
    qtbot.keyClick(planta.canvas, Qt.Key.Key_F11)
    assert planta.escala() == pytest.approx(escala * 0.5, rel=1e-6)
    # Ctrl+F8: janela anterior
    qtbot.keyClick(planta.canvas, Qt.Key.Key_F8, Qt.KeyboardModifier.ControlModifier)
    assert planta.escala() == pytest.approx(escala, rel=1e-6)
    # F8: janela por dois cantos (cliques que não viram pontos do Medir); o comando e a base continuam
    qtbot.keyClick(planta.canvas, Qt.Key.Key_F8)
    assert planta.transparente == {"tipo": "janela", "pontos": []}
    planta.clique(_pixel(planta, 4.0, 4.0))
    planta.mover_cursor(_pixel(planta, 8.0, 8.0))
    assert planta.caixa_selecao.isVisible()
    planta.clique(_pixel(planta, 8.0, 8.0))
    assert planta.transparente is None and not planta.caixa_selecao.isVisible()
    perto, (cx, cy) = planta.estado_da_vista()
    assert perto > escala and (cx, cy) == pytest.approx((6.0, 6.0), abs=0.05)   # 4 × 4 m no meio da tela
    assert planta.comando == comando and planta.base == (1.0, 1.0)
    # Alt+F8: deslocamento por dois cliques, de (5; 5) a (6; 5,5): o centro anda (−1; −0,5)
    qtbot.keyClick(planta.canvas, Qt.Key.Key_F8, Qt.KeyboardModifier.AltModifier)
    assert planta.transparente == {"tipo": "deslocar", "pontos": []}
    planta.clique(_pixel(planta, 5.0, 5.0))
    planta.clique(_pixel(planta, 6.0, 5.5))
    _e, centro2 = planta.estado_da_vista()
    assert centro2 == pytest.approx((cx - 1.0, cy - 0.5), abs=2 / perto)
    assert planta.comando == comando and planta.base == (1.0, 1.0)
    # Shift+F8: janela total; Esc no transparente só cancela ele
    qtbot.keyClick(planta.canvas, Qt.Key.Key_F8, Qt.KeyboardModifier.ShiftModifier)
    qtbot.keyClick(planta.canvas, Qt.Key.Key_F8)
    qtbot.keyClick(planta.canvas, Qt.Key.Key_Escape)
    assert planta.transparente is None and planta.comando == comando
    # o ortogonal fica no F10
    antes = "Ortogonal" in planta.snaps_ligados
    qtbot.keyClick(planta.canvas, Qt.Key.Key_F10)
    assert ("Ortogonal" in planta.snaps_ligados) != antes
