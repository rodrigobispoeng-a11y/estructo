"""Capturas e GIF da AS.2d (o IFC revisado atualiza o edifício): xvfb-run python tools/bench/capturar_as2d.py <pasta>, com QT_SCALE_FACTOR=2 para a
mensagem. Os dois arquivos são sintéticos, os do teste."""
from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def main(pasta: str) -> None:
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from PIL import Image
    from test_ifc_revisado_as2d import _obra, _primeira, _crua

    from estructo.aplicacoes import numerar_pecas as np_
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.pecas_soldadas import JanelaPecasEConjuntos
    from estructo_ui.janelas.revisao_ifc import JanelaRevisaoIFC
    from estructo_ui.principal import edificio_do_ifc
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida, tmp = Path(pasta), Path(tempfile.mkdtemp())
    saida.mkdir(parents=True, exist_ok=True)
    e, h = _primeira(tmp, lambda a: _obra(a, filas=5, t={0: 16.0, 1: 16.0, 2: 19.0, 3: 19.0, 4: 22.0}))
    e.nome = "Galpão"
    h.executar(np_.numerar(e))
    _crua(tmp, lambda a: _obra(a, filas=5, t={0: 16.0, 1: 25.0, 2: 19.0, 3: 19.0, 4: 22.0}, sem=(3,), extra=True, ordem=-1), "Galpão R01.ifc")
    j = JanelaPrincipal()
    j.resize(1360, 800)
    j.definir_projeto(h.projeto)
    j.move(0, 0)
    j.show()

    def esperar(n: int = 30) -> None:
        for _ in range(n):
            app.processEvents()
    quadros = []

    def quadro(sobre=None, vezes: int = 1) -> None:
        if sobre is not None:
            sobre.move((j.width() - sobre.width()) // 2, (j.height() - sobre.height()) // 2)
            sobre.raise_()
        fim = time.monotonic() + 1.5                          # o 3D e a planta se desenham depois do comando
        while time.monotonic() < fim:
            app.processEvents()
        arquivo = tmp / f"q{len(quadros)}.png"
        app.primaryScreen().grabWindow(0, 0, 0, j.width(), j.height()).save(str(arquivo))        # a tela toda: o 3D não sai no grab da janela
        quadros.append((arquivo, vezes))
    quadro(vezes=2)

    def perguntar(_janela, arquivo, revisao) -> str:
        d = JanelaRevisaoIFC(arquivo, revisao, j)
        d.show()
        esperar()
        d.grab().save(str(saida / "as2d-1-revisao.png"))
        quadro(d, 3)
        d.outro.setChecked(True)
        quadro(d)
        d.atualizar.setChecked(True)
        quadro(d)
        d.close()
        return "atualizar"
    edificio_do_ifc.perguntar = perguntar
    assert edificio_do_ifc.importar(j, str(tmp / "Galpão R01.ifc"))
    quadro(vezes=3)
    m = JanelaPecasEConjuntos(j.projeto, j.projeto.edificios[0], lambda d: False, marcas=True)
    m.resize(1100, 520)
    m.show()
    esperar()
    m.grab().save(str(saida / "as2d-2-marcas-depois.png"))
    quadro(m, 3)
    imagens = [Image.open(a).convert("RGB") for a, _v in quadros]
    imagens = [i.resize((1360, round(i.height * 1360 / i.width))).quantize(96) for i in imagens]
    imagens[0].save(saida / "as2d-uso.gif", save_all=True, append_images=imagens[1:], duration=[1200 * v for _a, v in quadros], loop=0)


if __name__ == "__main__":
    main(sys.argv[1])
