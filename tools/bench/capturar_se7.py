"""SE.7: capturas da janela «Interação solo-estrutura» no edifício de exemplo.

capturar_se7.py <raiz do repo> <projeto .estr> <pasta de saída>

Acrescenta duas sondagens inventadas ao pavimento dos blocos e o vento (35 m/s), processa pelo botão da janela com as molas mínimas pela metade e as máximas em
dobro e grava a janela no botão da faixa, nas seis abas e no tema escuro, em escala 2. Rodar com xvfb-run e QT_QPA_PLATFORM=xcb."""
import os
import sys
import time

FUROS = (("SP-01", 9.0, 2.0, (3, 4, 5, 6, 8, 9, 11, 13, 15, 18, 20, 22, 25, 28, 30, 33, 35, 38, 40, 42)),
         ("SP-02", 19.0, 9.0, (2, 3, 4, 6, 7, 9, 10, 12, 14, 16, 19, 21, 24, 26, 29, 31, 34, 36, 39, 41)))
CAMADAS = ((0.0, 4.0, "Argila arenosa"), (4.0, 9.0, "Areia siltosa"), (9.0, 14.0, "Silte arenoso"), (14.0, 20.0, "Areia"))

if __name__ == "__main__":
    raiz, estr, saida = sys.argv[1:4]
    sys.path.insert(0, raiz)
    os.chdir(raiz)
    os.makedirs(saida, exist_ok=True)
    os.environ.setdefault("QT_SCALE_FACTOR", "2")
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
    edificio.vento.v0 = 35.0
    pav = next(p for p in edificio.pavimentos if p.blocos)
    for nome, x, y, golpes in FUROS:
        pav.sondagens.append(Sondagem(nome, x=x, y=y, cota_boca=0.0, nivel_agua=6.0, nspt=[(float(i + 1), float(n)) for i, n in enumerate(golpes)],
                                      camadas=[CamadaSolo(a, b, s, s) for a, b, s in CAMADAS]))
    principal = JanelaPrincipal(QSettings(os.path.join(saida, "pref.ini"), QSettings.Format.IniFormat))
    principal.projeto = projeto
    janela = principal.abrir_interacao_solo()
    for lado in ("vertical", "horizontal"):
        janela.fatores[f"portico_molas_{lado}_minimo"].setValue(0.5)
        janela.fatores[f"portico_molas_{lado}_maximo"].setValue(2.0)

    def capturar(nome):
        app.processEvents()
        janela.grab().save(os.path.join(saida, nome + ".png"))
    capturar("0-antes")
    t = time.perf_counter()
    janela.botao_processar.click()
    print(janela.modelo.avisos)
    print(f"processado em {time.perf_counter() - t:.1f} s: {janela.estado.text()}", flush=True)
    for aba, nome in enumerate(("1-diagramas", "2-esforcos", "3-molas")):
        janela.abas.setCurrentIndex(aba)
        capturar(nome)
    t = time.perf_counter()
    janela.abas.setCurrentIndex(3)
    capturar("6-armadura")
    print(f"armadura do 1º bloco em {time.perf_counter() - t:.2f} s", flush=True)
    t = time.perf_counter()
    for nome in ("tensoes", "bacia"):
        janela.abas.setCurrentIndex(janela.abas.currentIndex() + 1)
        capturar("7-tensoes" if nome == "tensoes" else "8-bacia")
    print(f"tensões e bacia em {time.perf_counter() - t:.2f} s", flush=True)
    t = time.perf_counter()
    folhas = janela.gravar_relatorio(os.path.join(saida, "relatorio.pdf"))
    print(f"relatório de {folhas} folhas em {time.perf_counter() - t:.2f} s", flush=True)
    janela.abas.setCurrentIndex(0)
    janela.tabela_blocos.selectRow(1)
    janela.combinacao.setCurrentIndex(1)
    capturar("4-servico-segundo-bloco")
    tema.definir_tema("escuro")
    aplicar_tema(app)
    janela._mostrar()
    capturar("5-escuro")
    os._exit(0)
