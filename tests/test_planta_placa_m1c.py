"""M1c (ADR-0018, protótipo): a planta desenhada pela placa de vídeo, a parte que roda sem placa.

O desenho na placa (OpenGL 3.3) só se mede no notebook (`tools/medir_planta_placa.py`); aqui vão as contas da CPU:

1. Caminhos → traços e triângulos, com oráculos à mão: subcaminhos separados não se ligam, o tracejado conta a
   distância ao longo do caminho, o furo da regra par-ímpar fica vazio (área = externa − interna) e a ordem de
   empilhamento do Qt vira profundidade.
2. O que fica com o Qt (camada transitória: prévia, grips, brilho; itens que ignoram a escala).
3. Oráculo da atualização por partes: depois de cada comando da planta (os mesmos passos do teste da MS.2), os
   registros guardados na placa, refeitos só onde mudou, são iguais aos de uma montagem inteira nova da mesma cena
   (registros de cada item e ordem de empilhamento entre os itens).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

EXEMPLO = Path(__file__).resolve().parents[1] / "exemplos" / "Edificio-exemplo-completo.estr"


def _caneta(cor="red", largura=0.0, estilo=None):
    from PySide6.QtGui import QColor, QPen
    caneta = QPen(QColor(cor), largura)
    caneta.setCosmetic(True)
    if estilo is not None:
        caneta.setStyle(estilo)
    return caneta


def _montar(*itens):
    from estructo_ui.desenho2d import placa_tracos as pt
    lote = pt.novo_lote()
    for k, item in enumerate(itens):
        tipo, _ = pt.ler_item(lote, item, k)
        assert tipo == pt.PLACA
    return pt.montar(lote)


def test_subcaminhos_nao_se_ligam(qtbot):
    from PySide6.QtGui import QPainterPath
    from PySide6.QtWidgets import QGraphicsPathItem
    c = QPainterPath()
    c.moveTo(0, 0)
    c.lineTo(1, 1)
    c.moveTo(2, 0)
    c.lineTo(3, 1)
    c.lineTo(4, 0)
    item = QGraphicsPathItem(c)
    item.setPen(_caneta())
    tracos, dono, vertices, _ = _montar(item)
    assert len(tracos) == 3 and len(vertices) == 0          # 1 + 2 segmentos; o salto (1,1)→(2,0) não é traço
    pares = {(tuple(a), tuple(b)) for a, b in zip(tracos["p0"].tolist(), tracos["p1"].tolist())}
    assert pares == {((0, 0), (1, 1)), ((2, 0), (3, 1)), ((3, 1), (4, 0))}
    assert set(dono.tolist()) == {0}


def test_tracejado_conta_a_distancia_ao_longo_do_caminho(qtbot):
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QPainterPath
    from PySide6.QtWidgets import QGraphicsPathItem
    c = QPainterPath()
    c.moveTo(0, 0)
    c.lineTo(3, 0)
    c.lineTo(3, 4)                                          # 3 + 4 = 7 de comprimento
    item = QGraphicsPathItem(c)
    item.setPen(_caneta(estilo=Qt.PenStyle.DashLine))
    tracos, _, _, _ = _montar(item)
    distancias = sorted(tracos["par"][:, 2].tolist())       # distância do início de cada segmento
    assert distancias == pytest.approx([0.0, 3.0])
    assert tracos["tr0"][0].tolist() == pytest.approx([4.0, 2.0, 0.0, 0.0])   # traço 4, vão 2 (DashLine do Qt)


def test_caneta_fina_leva_o_eixo_maior_e_as_pontas_como_o_qt(qtbot):
    """IU.F77: o tracejado da caneta fina segue o QCosmeticStroker (qcosmeticstroker.cpp, Qt 6), que conta o padrão
    em 1/64 de pixel (int(v * 64), mínimo 1) no eixo MAIOR de cada segmento e passa o resto do padrão ao segmento
    seguinte do mesmo subcaminho; as pontas quadradas (meio pixel) só no começo e no fim de subcaminho aberto.
    Oráculo à mão: caminho aberto (0,0) → (3,0) → (3,4) → (5,5): eixos maiores 3, 4 e 2 → antes de cada segmento
    0, 3 e 7; sinais 1 (começo), 4 (meio, a ponta do começo já passou) e 2 + 4 (fim). Retângulo: fechado, sem pontas.
    Padrão (0,102; 0,1) px → int(6,528) = 6 e int(6,4) = 6 → 6/64 e 6/64."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QPainterPath
    from PySide6.QtWidgets import QGraphicsPathItem, QGraphicsRectItem
    c = QPainterPath()
    c.moveTo(0, 0)
    c.lineTo(3, 0)
    c.lineTo(3, 4)
    c.lineTo(5, 5)
    aberto = QGraphicsPathItem(c)
    caneta = _caneta()
    caneta.setDashPattern([0.102, 0.1])
    aberto.setPen(caneta)
    fechado = QGraphicsRectItem(0, 0, 2, 1)
    fechado.setPen(_caneta(estilo=Qt.PenStyle.DashLine))
    tracos, donos, _, _ = _montar(aberto, fechado)
    a = tracos[donos == 0]
    assert a["qm"][:, 0].tolist() == pytest.approx([0.0, 3.0, 7.0])
    assert a["qm"][:, 1].tolist() == [1.0, 4.0, 6.0]
    assert a["tr0"][0].tolist() == [6 / 64, 6 / 64, 0.0, 0.0]
    f = tracos[donos == 1]
    assert len(f) == 4 and f["qm"][:, 1].tolist() == [0.0] * 4


def test_furo_par_impar_fica_vazio(qtbot):
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QBrush, QColor, QPainterPath, QPen
    from PySide6.QtWidgets import QGraphicsPathItem
    c = QPainterPath()
    c.setFillRule(Qt.FillRule.OddEvenFill)
    c.addRect(0, 0, 10, 8)
    c.addRect(2, 2, 3, 2)                                   # furo 3 × 2
    item = QGraphicsPathItem(c)
    item.setPen(QPen(Qt.PenStyle.NoPen))
    item.setBrush(QBrush(QColor("blue")))
    tracos, _, vertices, _ = _montar(item)
    assert len(tracos) == 0
    p = vertices["p"].reshape(-1, 3, 2).astype(np.float64)
    area = 0.5 * np.abs((p[:, 1, 0] - p[:, 0, 0]) * (p[:, 2, 1] - p[:, 0, 1])
                        - (p[:, 2, 0] - p[:, 0, 0]) * (p[:, 1, 1] - p[:, 0, 1]))
    assert area.sum() == pytest.approx(10 * 8 - 3 * 2, abs=1e-4)


def test_empilhamento_vira_profundidade(qtbot):
    """Na montagem inteira, o item mais acima no Qt fica mais perto (profundidade menor)."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QBrush, QColor
    from PySide6.QtWidgets import QGraphicsScene
    from estructo_ui.desenho2d import placa
    cena = QGraphicsScene()
    cena.setSceneRect(-10, -10, 30, 30)
    baixo = cena.addRect(0, 0, 4, 4, _caneta("black"), QBrush(QColor("red")))
    cima = cena.addRect(1, 1, 4, 4, _caneta("black"), QBrush(QColor("blue")))
    baixo.setZValue(1.0)
    cima.setZValue(1.0)                                     # mesmo Z: vale a ordem de entrada
    cp = placa.CenaNaPlaca(cena)
    cp.montar_tudo_agora()
    z_baixo = cp.vertices["z"][cp.dono_v == id(baixo)]
    z_cima = cp.vertices["z"][cp.dono_v == id(cima)]
    assert z_cima.max() < z_baixo.min()
    cima.stackBefore(baixo)
    assert cena.items(Qt.SortOrder.AscendingOrder)[0] is cima
    cp.montar_tudo_agora()
    assert cp.vertices["z"][cp.dono_v == id(baixo)].max() < cp.vertices["z"][cp.dono_v == id(cima)].min()
    cp.soltar()


def test_camada_transitoria_e_itens_fixos_na_tela_ficam_com_o_qt(qtbot):
    from PySide6.QtWidgets import QGraphicsItem, QGraphicsRectItem
    from estructo_ui.desenho2d import placa_tracos as pt
    previa = QGraphicsRectItem(0, 0, 1, 1)
    previa.setData(1, "previa")
    grip = QGraphicsRectItem(0, 0, 1, 1)
    grip.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)
    comum = QGraphicsRectItem(0, 0, 1, 1)
    escondido = QGraphicsRectItem(0, 0, 1, 1)
    escondido.setVisible(False)
    assert pt.tipo_do_item(previa) == pt.QT
    assert pt.tipo_do_item(grip) == pt.QT
    assert pt.tipo_do_item(comum) == pt.PLACA
    assert pt.tipo_do_item(escondido) == pt.NADA


def test_texto_romans_vira_tracos(qtbot):
    from PySide6.QtGui import QFont
    from estructo_ui.desenho2d import placa_tracos as pt
    from estructo_ui.desenho2d import texto_romans as tr
    texto = tr.TextoCad("V12 20x60")
    texto.setFont(QFont(tr.NOME_NA_TELA))
    assert pt._texto_romans(texto)
    tracos, _, vertices, _ = _montar(texto)
    assert len(tracos) > 20 and len(vertices) == 0


# --- atualização por partes × montagem inteira --------------------------------------------------------------------

def _por_item(cp):
    """Registros de cada item sem a profundidade (que muda de escala entre uma montagem e outra)."""
    saida = {}
    tr = cp.tracos.copy()
    tr["par"][:, 3] = 0.0
    for dono, reg in zip(cp.dono_tr.tolist(), tr.tobytes and [r.tobytes() for r in tr]):
        saida.setdefault(("t", dono), []).append(reg)
    vs = cp.vertices.copy()
    vs["z"] = 0.0
    for dono, reg in zip(cp.dono_v.tolist(), [r.tobytes() for r in vs]):
        saida.setdefault(("v", dono), []).append(reg)
    return {k: sorted(v) for k, v in saida.items()}


def _ordem(cp) -> set[tuple[int, int]]:
    """Pares (de baixo, de cima) de itens que se sobrepõem na tela, pela profundidade dos registros: só nos que se
    tocam a ordem muda o desenho (a montagem inteira numera todos; a atualização só põe os novos entre os vizinhos)."""
    prof: dict[int, float] = {}
    caixa: dict[int, list] = {}
    for dono, z, a, b in zip(cp.dono_tr.tolist(), cp.tracos["par"][:, 3].tolist(), cp.tracos["p0"].tolist(),
                             cp.tracos["p1"].tolist()):
        prof[dono] = z
        c = caixa.setdefault(dono, [1e18, 1e18, -1e18, -1e18])
        c[:] = [min(c[0], a[0], b[0]), min(c[1], a[1], b[1]), max(c[2], a[0], b[0]), max(c[3], a[1], b[1])]
    for dono, z, p in zip(cp.dono_v.tolist(), cp.vertices["z"].tolist(), cp.vertices["p"].tolist()):
        prof[dono] = z
        c = caixa.setdefault(dono, [1e18, 1e18, -1e18, -1e18])
        c[:] = [min(c[0], p[0]), min(c[1], p[1]), max(c[2], p[0]), max(c[3], p[1])]
    donos = list(prof)
    cx = np.array([caixa[d] for d in donos])
    z = np.array([prof[d] for d in donos])
    toca = ((cx[:, None, 0] <= cx[None, :, 2]) & (cx[None, :, 0] <= cx[:, None, 2])
            & (cx[:, None, 1] <= cx[None, :, 3]) & (cx[None, :, 1] <= cx[:, None, 3]))
    acima = z[:, None] > z[None, :]                       # i embaixo de j (profundidade maior = mais ao fundo)
    i, j = np.nonzero(toca & acima)
    return {(donos[a], donos[b]) for a, b in zip(i.tolist(), j.tolist())}


@pytest.fixture(scope="module")
def obra():
    if not EXEMPLO.exists():
        pytest.skip("edifício-modelo ausente")
    from estructo.modelo import arquivo
    return arquivo.abrir(str(EXEMPLO))


def test_comandos_atualizam_a_placa_igual_a_montagem_inteira(qtbot, obra):
    from PySide6.QtWidgets import QApplication
    from estructo.modelo import comandos as cm
    from estructo_ui.desenho2d import placa
    from estructo_ui.planta import VistaPlanta
    ed = obra.edificios[0]
    pav = max(ed.pavimentos, key=lambda p: len(p.vigas) + len(p.lajes) + len(getattr(p, "desenhos", ())))
    h = cm.Historico(obra)
    vista = VistaPlanta(None)
    qtbot.addWidget(vista)
    vista.resize(1200, 800)
    vista.show()
    vista.carregar(ed, pav.id)
    cena = vista.cena
    cp = placa.CenaNaPlaca(cena)                            # sem vista: só as contas da CPU
    cp.montar_tudo_agora()
    pilares = [p for p in ed.pilares if any(f.elemento_id == p.id and f.camada == "ativo" for f in vista.figuras)]
    viga = pav.vigas[len(pav.vigas) // 2]
    pilar = pilares[len(pilares) // 2]

    def executar(*difs):
        for dif in difs:
            try:
                return vista.aplicar(h.executar(dif))
            except cm.ComandoRecusado:
                continue
        raise AssertionError("nenhum comando aceito")
    passos = [
        lambda: vista.aplicar(h.executar(cm.mover(ed, [pilar.id], 0.05, 0.0))),
        lambda: executar(*(cm.mover(ed, [viga.id], dx, dy) for dx, dy in ((0.0, 0.03), (0.03, 0.0), (0.0, -0.03)))),
        lambda: vista.aplicar(h.desfazer()),
        lambda: vista.aplicar(h.refazer()),
        lambda: vista.selecionar(frozenset([pilar.id])),
        lambda: vista.aplicar(h.executar(cm.apagar(ed, [viga.id]))),
        lambda: vista.aplicar(h.desfazer()),
    ]
    por_partes = 0
    for k, passo in enumerate(passos):
        passo()
        for _ in range(5):                                  # o Qt processa os itens sujos e emite as regiões
            QApplication.processEvents()
        cp.atualizar()
        if not cp.pronta:                                   # mudança grande: monta de novo (como a vista faz)
            cp.montar_tudo_agora()
        else:
            por_partes += 1
        nova = placa.CenaNaPlaca(cena)
        nova.montar_tudo_agora()
        ordem_nova, itens_nova, sobre_nova = _ordem(nova), _por_item(nova), {id(i) for i in nova.sobrepostos}
        nova.soltar()
        cena.placa = cp
        assert _por_item(cp) == itens_nova, f"passo {k}: registros"
        ordem = _ordem(cp)
        if ordem != ordem_nova:
            def nome(c):
                g = cp.itens.get(c)
                return (type(g[0]).__name__, g[0].data(1), g[0].zValue(), cp.chave.get(c)) if g else c
            so_aqui = [(nome(a), nome(b)) for a, b in sorted(ordem - ordem_nova)[:6]]
            so_la = [(nome(a), nome(b)) for a, b in sorted(ordem_nova - ordem)[:6]]
            raise AssertionError(f"passo {k}: empilhamento {len(ordem - ordem_nova)} {so_aqui} | {so_la}")
        assert {id(i) for i in cp.sobrepostos} == sobre_nova, f"passo {k}: camada do Qt"
    assert por_partes >= len(passos) - 1                    # os comandos vão pelo caminho por partes
    cp.soltar()


def test_mudanca_no_meio_da_montagem_vai_para_a_atualizacao(qtbot, obra, monkeypatch):
    """IU.F73 (13/12/2026): um comando entre as fatias da montagem não a recomeça (no notebook, a montagem do LAZER da
    OBRA-7 recomeçava a cada aviso e nunca terminava); o que mudou é refeito logo depois, e o resultado é o mesmo da
    montagem inteira nova (oráculo: `CenaNaPlaca` nova, montada de uma vez depois do comando)."""
    from PySide6.QtWidgets import QApplication
    from estructo.modelo import comandos as cm
    from estructo_ui.desenho2d import placa
    from estructo_ui.planta import VistaPlanta
    ed = obra.edificios[0]
    pav = max(ed.pavimentos, key=lambda p: len(p.vigas) + len(p.lajes) + len(getattr(p, "desenhos", ())))
    h = cm.Historico(obra)
    vista = VistaPlanta(None)
    qtbot.addWidget(vista)
    vista.resize(1200, 800)
    vista.show()
    vista.carregar(ed, pav.id)
    cena = vista.cena
    monkeypatch.setattr(placa, "FATIA_ITENS", 40)          # várias fatias também no edifício-modelo
    cp = placa.CenaNaPlaca(cena)
    assert not cp.montar_um_pouco() and not cp.montar_um_pouco()
    pilares = [p for p in ed.pilares if any(f.elemento_id == p.id and f.camada == "ativo" for f in vista.figuras)]
    vista.aplicar(h.executar(cm.mover(ed, [pilares[len(pilares) // 2].id], 0.05, 0.0)))
    for _ in range(5):
        QApplication.processEvents()
    assert cp._montagem is not None                         # a montagem seguiu, sem recomeçar
    while not cp.montar_um_pouco():
        QApplication.processEvents()
    assert cp.pendentes or cp.novos or cp.tirados           # o comando ficou anotado para depois
    cp.atualizar()
    assert cp.pronta
    nova = placa.CenaNaPlaca(cena)
    nova.montar_tudo_agora()
    ordem_nova, itens_nova, sobre_nova = _ordem(nova), _por_item(nova), {id(i) for i in nova.sobrepostos}
    nova.soltar()
    cena.placa = cp
    assert _por_item(cp) == itens_nova
    assert _ordem(cp) == ordem_nova
    assert {id(i) for i in cp.sobrepostos} == sobre_nova
    cp.soltar()
