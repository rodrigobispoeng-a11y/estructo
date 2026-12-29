"""BP.5: a aba «Telhas e painéis» da Central com as telhas novas, e a janela de duas delas.

QT_QPA_PLATFORM=xcb QT_SCALE_FACTOR=2 xvfb-run -a -s "-screen 0 3400x2300x24" python tools/bench/capturar_bp5.py <pasta de saída>"""
import os
import sys
import tempfile
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from PySide6.QtWidgets import QApplication

    from estructo.aco import biblioteca as bb
    from estructo.modelo import produtos_fechamento as pr
    from estructo.modelo import produtos_proprios as pp
    from estructo_ui.janelas import central_fechamentos as cf
    from estructo_ui.janelas import central_perfis as cp
    from estructo_ui.tema.qt import aplicar_tema
    saida = Path(sys.argv[1])
    saida.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)

    def foto(w, nome):
        w.show()
        for _ in range(60):
            app.processEvents()
        w.grab().save(str(saida / f"bp-5-{nome}.png"))
        print(nome)
    central = cp.CentralDePerfis(Path(tempfile.mkdtemp()) / bb.NOME_ARQUIVO)
    central.resize(1360, 640)
    central.abas.setCurrentWidget(central.fechamentos)
    for linha, produto, nome in ((pr.TELHA, "Trapezoidal 100/952", "telhas-de-aco"), (pr.FIBROCIMENTO, "Fibrocimento Kalhetão 90", "fibrocimento")):
        central.fechamentos.grupos.setCurrentRow(list(cf.NOTAS).index(linha))
        central.fechamentos.recarregar(produto)
        foto(central, nome)
    for produto, nome in (("Trapezoidal 35/1050", "35-1050"), ("Isotelha EPS 1000", "isotelha-eps")):
        foto(cf.JanelaProduto(pp.de_fabrica(produto, f"{produto} (cópia)"), f"Copiar {produto}", pp.problemas), nome)
    sys.stdout.flush()
    os._exit(0)
