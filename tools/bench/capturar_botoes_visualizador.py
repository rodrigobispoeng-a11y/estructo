"""Levantamento dos botões do visualizador de esforços (pedido do Eng. Rodrigo, 20/12/2026: «muitos botões»): abre o
pórtico espacial e a grelha de um pavimento, conta os botões por grupo e captura a janela inteira (tela do xvfb, que
pega o OpenGL).

Uso: xvfb-run -a -s "-screen 0 1920x1080x24" python tools/bench/capturar_botoes_visualizador.py <obra.estr> <pasta>
(rodar na raiz do repositório). Grava <pasta>/<modelo>.png e imprime a contagem."""
import os
import sys
import time

RAIZ = os.getcwd()
sys.path.insert(0, RAIZ)
os.environ.setdefault("ESTRUCTO_SEM_VIGIA", "1")
os.environ.setdefault("ESTRUCTO_PREPARO_FOLHAS", "0")
from PySide6.QtWidgets import QApplication, QComboBox, QSlider, QToolButton  # noqa: E402

app = QApplication([])
from estructo_ui.tema.qt import aplicar_tema  # noqa: E402

aplicar_tema(app, "claro")
from estructo.modelo import arquivo  # noqa: E402
from estructo_ui.janelas import visualizador_esforcos as vz  # noqa: E402


def bombear(s=0.5):
    fim = time.time() + s
    while time.time() < fim:
        app.processEvents()
        time.sleep(0.01)


def contar(j) -> list[tuple[str, int, int]]:
    """(grupo, botões, deslizantes/listas) na ordem da faixa."""
    from PySide6.QtWidgets import QLabel
    saida = []
    for t in j.findChildren(QLabel, "tituloGrupo"):
        g = t.parentWidget()
        saida.append((t.text(), len(g.findChildren(QToolButton)),
                      len(g.findChildren(QSlider)) + len(g.findChildren(QComboBox))))
    return saida


def main():
    projeto = arquivo.abrir(sys.argv[1])
    pasta = sys.argv[2]
    os.makedirs(pasta, exist_ok=True)
    ed = projeto.edificios[0]
    modelos = vz.va.modelos_do_edificio(ed)
    grelha = next((c for r, c in modelos if c and "#" not in c), None)
    for nome, chave in (("portico", ""), ("grelha", grelha)):
        j = vz.VisualizadorEsforcos(projeto, ed, chave, "My", em_segundo_plano=False)
        j.resize(1920, 1040)
        j.move(0, 0)
        j.show()
        bombear(3)
        tela = app.primaryScreen().grabWindow(0, 0, 0, 1920, 1040)
        tela.save(os.path.join(pasta, f"{nome}.png"))
        grupos = contar(j)
        total = sum(b for _g, b, _s in grupos)
        ativos = sum(1 for b in j.findChildren(QToolButton) if b.isVisible() and b.isEnabled())
        print(nome, "grupos", len(grupos), "botoes", total, "ativos", ativos)
        for g, b, s in grupos:
            print(f"   {g:22s} {b:3d} botões {s} controles")
        if os.environ.get("EXTRAS") and hasattr(j, "menu_elementos"):
            for botao, arq in ((j.menu_elementos, "menu-elementos"), (j.menu_modelo, "menu-modelo")):
                botao.defaultAction().menu().popup(botao.mapToGlobal(botao.rect().bottomLeft()))
                bombear(0.8)
                app.primaryScreen().grabWindow(0, 0, 0, 1920, 1040).save(os.path.join(pasta, f"{nome}-{arq}.png"))
                botao.defaultAction().menu().close()
                bombear(0.3)
            if chave:
                j.acao_flechas.setChecked(True)
                bombear(8)
                app.primaryScreen().grabWindow(0, 0, 0, 1920, 1040).save(os.path.join(pasta, f"{nome}-flechas.png"))
        j.close()
        bombear(1)


if __name__ == "__main__":
    main()
