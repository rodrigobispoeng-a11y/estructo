"""Capturas e GIF da AS.2g (treliças, terças, U e cantoneiras do IFC no 3D): xvfb-run python tools/bench/capturar_as2g.py <pasta>, com
QT_SCALE_FACTOR=2 para a mensagem. O arquivo é sintético, o do teste."""
from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def main(pasta: str) -> None:
    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from PIL import Image
    from test_ifc_advance_as2e import _Advance, _gravar
    from test_pecas_soltas_3d_as2g import galpao

    from estructo.bim import leitura_aco_ifc as la
    from estructo.cena3d import CaixaCorte
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida, tmp = Path(pasta), Path(tempfile.mkdtemp())
    saida.mkdir(parents=True, exist_ok=True)
    a = _Advance()
    galpao(a)
    crua = la.ler_sem_marcas(_gravar(a, tmp))
    crua.barras = []                                          # as soltas: desde a AS.2i, as que se ligam são barras do modelo
    e = la.montar(la.dar_marcas(crua), "Galpão")[0]
    j = JanelaPrincipal()
    j.resize(1360, 800)
    j.definir_projeto(Projeto(obra=Obra("Exemplo"), edificios=[e]))
    j.move(0, 0)
    j.show()
    v = j.vista_principal.vista3d
    quadros = []

    def quadro(nome: str = "", vezes: int = 1) -> None:
        fim = time.monotonic() + 1.5                          # o 3D se desenha depois do comando
        while time.monotonic() < fim:
            app.processEvents()
        arquivo = saida / f"as2g-{nome}.png" if nome else tmp / f"q{len(quadros)}.png"
        app.primaryScreen().grabWindow(0, 0, 0, j.width(), j.height()).save(str(arquivo))        # a tela toda: o 3D não sai no grab da janela
        quadros.append((arquivo, vezes))
    quadro()
    v.enquadrar()
    soltas = v.acoes_exatas["soltas"]
    quadro("1-galpao", 2)
    b = v.botao_exatas
    menu = b.menu()
    menu.popup(b.mapToGlobal(QPoint(0, -menu.sizeHint().height())))
    menu.setActiveAction(soltas)
    quadro("2-menu", 2)
    menu.close()
    soltas.trigger()
    quadro("3-desligadas", 2)
    soltas.trigger()
    quadro()
    x0, y0, z0, x1, y1, z1 = v._caixa_mostrada()  # noqa: SLF001
    v.cena.cortar(CaixaCorte((x0, 4.0, z0), (x1, y1, z1)))
    v.desenhar()
    quadro("4-corte", 2)
    imagens = [Image.open(q).convert("RGB") for q, _v in quadros[1:]]
    imagens = [i.resize((1360, round(i.height * 1360 / i.width))).quantize(96) for i in imagens]
    imagens[0].save(saida / "as2g-uso.gif", save_all=True, append_images=imagens[1:], duration=[1200 * n for _q, n in quadros[1:]], loop=0)


if __name__ == "__main__":
    main(sys.argv[1])
