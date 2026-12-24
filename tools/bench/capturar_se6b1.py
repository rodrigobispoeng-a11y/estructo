"""SE.6b1: capturas do tubulão no modelador: a janela, a planta, o 3D e o painel, no edifício de exemplo dos testes.

xvfb-run python tools/bench/capturar_se6b1.py <pasta de saída>"""
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]


def main(saida: str) -> None:
    sys.path.insert(0, str(RAIZ))
    os.makedirs(saida, exist_ok=True)
    os.environ.setdefault("QT_SCALE_FACTOR", "2")
    os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
    from PySide6.QtCore import QLocale
    from PySide6.QtTest import QTest
    QLocale.setDefault(QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil))
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.modelo import Obra, Projeto
    from estructo_ui import traducao_qt
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.tubuloes.lancamento import DialogoTubulao
    from tests.test_lancamento import edificio_exemplo
    aplicar_tema(app)
    traducao_qt.instalar(app)

    def gravar(alvo, nome):
        QTest.qWait(600)
        alvo.grab().save(os.path.join(saida, nome + ".png"))
    d = DialogoTubulao({"fuste": 1.0, "base": 2.2, "altura_base": 1.25})
    d.show()
    gravar(d, "1-janela")
    d.automatica.setChecked(False)
    d.altura_base.setValue(0.70)
    d.comprimento.setValue(3.0)
    gravar(d, "2-janela-avisos")
    d.close()
    janela = JanelaPrincipal()
    ed = edificio_exemplo()
    janela.definir_projeto(Projeto(obra=Obra("Exemplo", autores=["A"]), edificios=[ed]))
    janela.resize(1500, 900)
    janela.show()
    janela.ribbon.setCurrentIndex(janela.ribbon.nomes_das_abas().index("Fundações")) if "Fundações" in janela.ribbon.nomes_das_abas() else None
    janela.selecionar_na_arvore(janela.nos["Edifícios"].child(0).data())
    janela.definir_arranjo("Planta e 3D")
    janela.abrir_editor(janela.vista_principal.alvo)
    editor = janela.abas_centrais.currentWidget()
    fund = next(p for p in ed.pavimentos if p.nome == "Fundação")
    janela.barra_topo.pavimento.setCurrentIndex(janela.barra_topo.pavimento.findData(fund.id))
    app.processEvents()
    for k, pilar in enumerate(p for p in ed.pilares if p.nasce_pavimento_id == fund.id):
        base = (1.4, 1.6, 1.8)[k % 3]

        def aceitar(dialogo, base=base):
            dialogo.fuste.setValue(0.90)
            dialogo.base.setValue(base)
            dialogo.comprimento.setValue(6.0)
            return True
        janela.lancar_tubulao(aceitar)
        janela._selecionar_do_3d(frozenset({pilar.id}))
        janela.concluir_tubulao()
    janela._selecionar_do_3d(frozenset({fund.tubuloes[4].id}))
    vista = next(iter(editor.vistas3d.values()))
    vista.orientar((0.6, -1, 0.25))
    vista.enquadrar(None)
    editor.plantas["Planta"].enquadrar()
    QTest.qWait(1500)
    janela.screen().grabWindow(janela.winId()).save(os.path.join(saida, "3-modelador.png"))
    janela._selecionar_do_3d(frozenset())
    janela.definir_arranjo("Só planta")
    planta = janela.abas_centrais.currentWidget().plantas["Planta"]
    planta.enquadrar()
    gravar(planta, "4-planta")
    print([(t.nome, t.pilares) for t in fund.tubuloes], janela.statusBar().currentMessage())
    os._exit(0)


if __name__ == "__main__":
    main(sys.argv[1])
