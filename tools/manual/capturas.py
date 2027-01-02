"""Capturas do manual para a revisão: o menu na «Sobre», o leitor nos capítulos pedidos, a busca, um GIF do caminho e o PDF.

Uso: python tools/manual/capturas.py <pasta> [capítulo…]
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_SCALE_FACTOR", "2")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def main(pasta: Path, capitulos: list[str]) -> None:
    from PIL import Image
    from PySide6.QtCore import QPoint, QSettings
    from PySide6.QtGui import QPainter
    from PySide6.QtWidgets import QApplication
    app = QApplication([])
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    pasta.mkdir(parents=True, exist_ok=True)
    ini = QSettings(str(Path(tempfile.mkdtemp()) / "c.ini"), QSettings.Format.IniFormat)
    j = JanelaPrincipal(ini)
    j.show()
    quadros: list[Path] = []

    def foto(widget, nome: str, *menus) -> None:
        for _ in range(3):
            app.processEvents()
        imagem = widget.grab()
        p = QPainter(imagem)
        for menu, onde in menus:
            p.drawPixmap(onde, menu.grab())
        p.end()
        quadros.append(pasta / f"{nome}.png")
        imagem.save(str(quadros[-1]))

    j.abrir_sobre()
    sobre = j.janela_sobre
    foto(sobre, "1-sobre")
    menu = sobre.menu_manual
    botao = next(b for b in sobre.findChildren(type(sobre.findChild(object, "sobreManual"))) if b.menu() is menu)
    canto = botao.mapTo(sobre, QPoint(0, botao.height()))
    menu.popup(botao.mapToGlobal(QPoint(0, botao.height())))
    sub = next(a.menu() for a in menu.actions() if a.menu())
    sub.adjustSize()
    foto(sobre, "2-sobre-menu", (menu, canto), (sub, canto - QPoint(sub.sizeHint().width(), -30)))
    menu.close()
    sobre.close()
    m = j.abrir_manual("inicio")
    foto(m, "3-inicio")
    for c in capitulos:
        m.abrir(c)
        foto(m, f"4-{c}")
    m.busca.setText("copiar planta")
    m._buscar()
    foto(m, "5-busca")
    m.exportar_pdf(str(pasta / "Manual do Estructo.pdf"))
    imagens = [Image.open(q).convert("RGB") for q in quadros]
    largura, altura = 1000, max(round(i.height * 1000 / i.width) for i in imagens)
    telas = []
    for i in imagens:
        tela = Image.new("RGB", (largura, altura), "#E9ECF2")
        i = i.resize((largura, round(i.height * largura / i.width)), Image.LANCZOS)
        tela.paste(i, (0, (altura - i.height) // 2))
        telas.append(tela)
    telas[0].save(pasta / "manual.gif", save_all=True, append_images=telas[1:], duration=1800, loop=0)
    sys.stdout.flush()
    os._exit(0)                                             # o Qt offscreen trava ao fechar com a vista 3D aberta


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2:] or ["exemplo_sobrado", "planta", "vigas"])
