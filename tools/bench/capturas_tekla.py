"""Capturas da ponte com o Tekla (TK.1), no Windows com o Tekla aberto num modelo EST-… : `python capturas_tekla.py PASTA`.

Usa a ligação de verdade: importa o modelo aberto e, com ele, mostra a janela de enviar. Não grava nada no Tekla.
"""
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if sys.platform == "win32":
    os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6.QtWidgets import QApplication                              # noqa: E402

from estructo.tekla import ponte_windows as ponte                        # noqa: E402


def main(pasta, mudado=None):
    pasta.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app, "claro")
    from estructo_ui import comandos_tekla
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.consultas import JanelaResultadoConsulta
    from estructo_ui.janelas.tekla import DialogoTekla

    def foto(w, nome):
        w.show()
        for _ in range(60):
            app.processEvents()
        (w.grab() if app.platformName() == "offscreen" else app.primaryScreen().grabWindow(w.winId())).save(str(pasta / f"tk-2-{nome}.png"))
    j = JanelaPrincipal()
    j.resize(1600, 900)
    j.show()
    d = DialogoTekla("importar", ponte, pai=j)
    d.verificar()
    d.nome.setText("OBRA-1")
    foto(d, "janela-importar")
    d.close()

    def consulta(titulo, linhas, nota=""):
        w = JanelaResultadoConsulta(titulo, linhas, nota, j)
        foto(w, "relatorio-importar")
        w.close()
    j.comandos_modelador.mostrar_consulta = consulta
    comandos_tekla.pedir = lambda *a, **k: ("OBRA-1", False)
    print("importou", comandos_tekla.importar(j, ponte))
    j.trocar_etapa(8)
    abas = j.ribbon.nomes_das_abas()
    j.ribbon.setCurrentIndex(abas.index("Tekla"))
    foto(j, "obra-importada")
    d = DialogoTekla("atualizar", ponte, j._edificio_de_trabalho(), j)
    d.verificar()
    foto(d, "janela-atualizar")
    d.close()
    d = DialogoTekla("enviar", ponte, j._edificio_de_trabalho(), j)
    d.verificar()
    foto(d, "janela-enviar")
    d.close()
    if mudado is not None:                              # o modelo depois das mudanças feitas no Tekla
        from estructo.tekla.atualizar import planejar
        plano = planejar(j._edificio_de_trabalho(), mudado)
        w = JanelaResultadoConsulta("Atualizar pelo Tekla", plano.linhas, comandos_tekla.NOTA_ATUALIZAR, j, confirmar="Aplicar")
        foto(w, "lista-atualizar")
        w.close()
        j._executar_dominio(plano.diferenca)
        foto(j, "depois-de-atualizar")
    return j


if __name__ == "__main__":
    main(Path(sys.argv[1]))
