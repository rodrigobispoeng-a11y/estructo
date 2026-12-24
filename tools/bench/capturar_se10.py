"""SE.10: capturas da bacia de recalques do edifício inteiro, com blocos sobre estacas e sapatas.

capturar_se10.py <raiz do repo> <projeto .estr> <pasta de saída>

Acrescenta as duas sondagens inventadas do `capturar_se7`, processa o conjunto pelo botão da janela e grava a aba da bacia (claro e escuro), a
Central de avisos e o relatório em PDF, em escala 2. Rodar com xvfb-run e QT_QPA_PLATFORM=xcb."""
import os
import sys
import time

if __name__ == "__main__":
    raiz, estr, saida = sys.argv[1:4]
    sys.path[:0] = [raiz, os.path.dirname(os.path.abspath(__file__))]
    os.chdir(raiz)
    os.makedirs(saida, exist_ok=True)
    os.environ.setdefault("QT_SCALE_FACTOR", "2")
    from capturar_se7 import CAMADAS, FUROS
    from PySide6.QtCore import QLocale, QSettings
    QLocale.setDefault(QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil))
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.modelo import arquivo as arq
    from estructo.modelo.sondagens import CamadaSolo, Sondagem
    from estructo_ui import tema
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    projeto = arq.abrir(estr)
    edificio = projeto.edificios[0]
    pav = next(p for p in edificio.pavimentos if p.blocos or p.sapatas)
    for nome, x, y, golpes in FUROS:
        pav.sondagens.append(Sondagem(nome, x=x, y=y, cota_boca=0.0, nivel_agua=6.0, nspt=[(float(i + 1), float(n)) for i, n in enumerate(golpes)],
                                      camadas=[CamadaSolo(a, b, s, s) for a, b, s in CAMADAS]))
    principal = JanelaPrincipal(QSettings(os.path.join(saida, "pref.ini"), QSettings.Format.IniFormat))
    principal.projeto = projeto
    principal.resize(1500, 900)
    principal.atualizar_central(mostrar=False)
    janela = principal.abrir_interacao_solo()

    def capturar(widget, nome):
        app.processEvents()
        widget.grab().save(os.path.join(saida, nome + ".png"))
    t = time.perf_counter()
    janela.botao_processar.click()
    print(f"processado em {time.perf_counter() - t:.1f} s: {janela.estado.text()}", flush=True)
    t = time.perf_counter()
    janela.abas.setCurrentWidget(janela.bacia)
    capturar(janela, "1-bacia")
    print(f"mapa em {time.perf_counter() - t:.2f} s", flush=True)
    for a in principal.central.avisos():
        if a.codigo.startswith("REC"):
            print(a.codigo, a.mensagem, flush=True)
    c = principal.central_avisos
    c.setParent(None)
    c.resize(1300, 330)
    c.show()
    c.filtro_origem.setCurrentIndex(next(i for i in range(c.filtro_origem.count()) if "ecalques" in c.filtro_origem.itemText(i)))
    capturar(c, "2-central")
    t = time.perf_counter()
    folhas = janela.gravar_relatorio(os.path.join(saida, "relatorio.pdf"))
    print(f"relatório de {folhas} folhas em {time.perf_counter() - t:.2f} s", flush=True)
    tema.definir_tema("escuro")
    aplicar_tema(app)
    janela._mostrar()
    capturar(janela, "3-bacia-escuro")
    os._exit(0)
