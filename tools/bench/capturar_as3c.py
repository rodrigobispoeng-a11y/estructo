"""Capturas e GIF da AS.3c (detalhe diferente de cada lado do pilar na biblioteca): xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_as3c.py <pasta>.

A biblioteca é um arquivo temporário; a do escritório não se lê nem se grava. O galpão é o dos testes, sem dados de obra."""
from __future__ import annotations

import io
import os
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def main(pasta: str) -> None:
    os.environ["ESTRUCTO_BIBLIOTECA_LIGACOES"] = str(Path(tempfile.mkdtemp()) / "exemplo.estructo-ligacoes.json")
    from PIL import Image
    from PySide6.QtCore import QBuffer, QPoint
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QPushButton
    from test_biblioteca_dois_lados_as3c import par
    from test_ligacoes_do_projeto_met29 import leitura
    from test_ligacoes_do_projeto_met29d import com_opostas, no_meio
    app = QApplication.instance() or QApplication([])
    from estructo.aco import ligacao_tipos as lt
    from estructo.aplicacoes import ligacoes_da_biblioteca as lb
    from estructo.aplicacoes import ligacoes_do_projeto as lj
    from estructo.modelo import biblioteca_ligacoes as bl
    from estructo.modelo import ligacoes_modelo as lgm
    from estructo.modelo import ligacoes_projeto as lgp
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.biblioteca_ligacoes import DialogoDetalhe
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)

    quadros: list[tuple] = []                                # (imagem, ms) do GIF

    def foto(nome: str, janela, ms: int = 0) -> None:
        QTest.qWait(900)
        imagem = app.primaryScreen().grabWindow(janela.winId())
        if nome:
            imagem.save(str(saida / f"as3c-{nome}.png"))
        if ms:
            dados = QBuffer()
            dados.open(QBuffer.OpenModeFlag.WriteOnly)
            imagem.save(dados, "PNG")
            quadros.append((Image.open(io.BytesIO(bytes(dados.data()))).convert("RGB"), ms))

    g = com_opostas(True)                                    # a obra de onde vem o detalhe
    d = lb.da_ligacao(g.e, par(g), "Galpão de exemplo")
    d.nome, d.nota = "Topo W 310 e W 250 no HP 250", "Chapa de 25 na W 310 e de 19 na W 250"

    n = com_opostas(True)                                    # a obra nova
    j = JanelaPrincipal()
    j.definir_projeto(n.projeto)
    e, bib = j.projeto.edificios[0], j.ligacoes.biblioteca
    dialogo = DialogoDetalhe(bib.ler(), d, j)
    dialogo.show()
    foto("1-guardar", dialogo)
    dialogo.close()
    assert bib.mudar(lambda b: bl.guardar(b, d))
    jan = bib.abrir()
    foto("2-biblioteca", jan, 3000)
    jan.close()

    a, b = no_meio(n, lgp.MESA)
    vista = j.abrir_vista_de_trabalho()
    vista.resize(1700, 960)
    vista.acao_rotulos.setChecked(False)
    vista.abrir_3d()
    q = vista.quadro_3d
    q.olhar(300.0, 15.0)
    q.grab()
    q._ajustar = False  # noqa: SLF001
    q.camera.alvo, q.camera.escala = a.ponto, 800.0
    foto("", vista, 1200)
    vista.usar(lgm.TOPO)
    foto("", vista, 1000)
    for i in (a.pecas[0], a.pecas[1], b.pecas[0]):
        vista._peca_clicada(i, i != a.pecas[0])  # noqa: SLF001
        q.camera.alvo, q.camera.escala = a.ponto, 800.0
        foto("3-criar-no-3d" if i == b.pecas[0] else "", vista, 2500 if i == b.pecas[0] else 1000)
    assert vista.aplicar_ligacao(), vista.statusBar().currentMessage()
    vista._esc()  # noqa: SLF001
    q.camera.alvo, q.camera.escala = a.ponto, 800.0
    foto("", vista, 1200)
    for lado, nome in ((a, ""), (b, "4-no-3d")):             # uma ligação e depois a outra: a chapa de 25 e a de 19
        vista._mostrar_ligacao(next(m for m in e.ligacoes_metalicas if m.pecas[0] == lado.pecas[0]), escolher=True)  # noqa: SLF001
        q.camera.alvo, q.camera.escala = a.ponto, 800.0
        foto(nome, vista, 2500)
    vista._esc()  # noqa: SLF001
    for k in range(1, 13):
        q.olhar(300.0 + 30 * k, 15.0)
        q.grab()
        q._ajustar = False  # noqa: SLF001
        q.camera.alvo, q.camera.escala = a.ponto, 800.0
        foto("", vista, 250)

    [x], _texto = bib.nas_novas([lj.nova(leitura(n), [a, b], lt.TOPO)])
    j.ligacoes.guardar(x)
    lista = j.ligacoes.abrir_lista()
    lista.resize(1300, 520)
    lista.arvore.expandAll()
    lista.arvore.clearSelection()
    lista.arvore.topLevelItem(0).setSelected(True)
    lista._montar_menu_da_biblioteca()  # noqa: SLF001
    botao = next(w for w in lista.findChildren(QPushButton) if w.menu() is lista.menu_biblioteca)
    lista.menu_biblioteca.popup(botao.mapToGlobal(QPoint(0, -120)))
    foto("5-ligacoes-do-projeto", lista)
    lista.menu_biblioteca.close()
    j.ligacoes.fechar()
    folha = (1360, 768)
    telas = []
    for im, _ms in quadros:                                  # todas do mesmo tamanho, no centro
        im.thumbnail(folha, Image.Resampling.LANCZOS)
        tela = Image.new("RGB", folha, "#F3F4F8")
        tela.paste(im, ((folha[0] - im.width) // 2, (folha[1] - im.height) // 2))
        telas.append(tela.quantize(128, dither=Image.Dither.NONE))
    telas[0].save(saida / "as3c-detalhe-por-lado.gif", save_all=True, append_images=telas[1:], duration=[ms for _im, ms in quadros], loop=0)


if __name__ == "__main__":
    main(sys.argv[1])
