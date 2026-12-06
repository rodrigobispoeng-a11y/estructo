"""Recentes do Início com a vista 3D do edifício (pedido do Eng. Rodrigo, 05/12/2026, thread «LAYOUT E INTERFACE»:
«mostre as miniaturas do edifício em 3D»). Teste de tela, sem cálculo. Oráculos: o ícone do recente deixa de ser o
esquema de andares quando há a vista 3D guardada; abrir o projeto pede o 3D de cada edifício sem miniatura; o ícone
volta ao esquema quando a vista 3D não existe."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor

from estructo_ui import recentes as rec
from estructo_ui.principal import miniaturas_modelo as mm


def _difere(a: QColor, b: QColor, tol: int = 24) -> bool:
    return max(abs(a.red() - b.red()), abs(a.green() - b.green()), abs(a.blue() - b.blue())) > tol


def _diferentes(a, b) -> int:
    return sum(1 for x in range(0, a.width(), 3) for y in range(0, a.height(), 3)
               if _difere(a.pixelColor(x, y), b.pixelColor(x, y)))


def test_abrir_pede_o_3d_e_os_recentes_mostram_a_vista(qtbot, tmp_path):
    from estructo.modelo import arquivo as arq
    from estructo_ui.janela_principal import JanelaPrincipal
    from tools.exemplo_3d import projeto_exemplo
    p = projeto_exemplo(recursos_recentes=False)
    e = p.edificios[0]
    obra = tmp_path / f"Obra{arq.EXTENSAO}"
    arq.salvar(p, obra)
    r = rec.Recente(str(obra), e.id, e.nome, p.obra.nome, len(e.instancias()), "2026-12-05T20:00")
    esquema = rec.icone(r).toImage()                     # sem vista 3D guardada: o esquema de andares
    assert rec.imagem_3d_guardada(str(obra), e.id) is None

    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    assert j.abrir_projeto(str(obra))
    pasta = mm.MiniaturasModelo.pasta_do_projeto(str(obra))
    qtbot.waitUntil(lambda: (pasta / f"edificio-{e.id}.png").is_file(), timeout=20000)
    j.close()

    assert rec.imagem_3d_guardada(str(obra), e.id) is not None
    pagina = rec.PaginaRecentes()
    qtbot.addWidget(pagina)
    pagina.mostrar([r])
    item = pagina.grade.item(0)
    assert item.data(Qt.ItemDataRole.UserRole) == r
    icone = item.icon().pixmap(rec.LARGURA, rec.ALTURA).toImage().scaled(esquema.size())
    assert _diferentes(icone, esquema) > 0.05 * (esquema.width() // 3) * (esquema.height() // 3)
    assert pagina.grade.iconSize().width() == rec.LARGURA and pagina.grade.iconSize().height() == rec.ALTURA
