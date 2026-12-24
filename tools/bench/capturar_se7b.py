"""SE.7b e SE.7e: capturas da aba «Fundações e solo» da janela da interação solo-estrutura no edifício de exemplo.

capturar_se7b.py <raiz do repo> <projeto .estr> <pasta de saída>

Acrescenta três sondagens inventadas (as duas do `capturar_se7` e mais uma); escolhe um furo para
dois blocos, fixa linhas das tabelas nos três tipos de fundação e grava a aba nos dois temas, o edifício processado e o relatório, em escala 2. Rodar com xvfb-run e QT_QPA_PLATFORM=xcb."""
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
    import estructo.fundacoes.estacas.detalhe  # noqa: F401 (no Linux os processos nascem por fork e herdariam a trava desta importação em outra linha)
    from estructo.modelo import arquivo as arq
    from estructo.modelo.sondagens import CamadaSolo, Sondagem
    from estructo_ui import tema
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    projeto = arq.abrir(estr)
    edificio = projeto.edificios[0]
    pav = next(p for p in edificio.pavimentos if p.blocos)
    for nome, x, y, golpes in (*FUROS, ("SP-03", 2.0, 11.0, tuple(n + 2 for n in FUROS[0][3]))):
        pav.sondagens.append(Sondagem(nome, x=x, y=y, cota_boca=0.0, nivel_agua=6.0, nspt=[(float(i + 1), float(n)) for i, n in enumerate(golpes)],
                                      camadas=[CamadaSolo(a, b, s, s) for a, b, s in CAMADAS]))
    principal = JanelaPrincipal(QSettings(os.path.join(saida, "pref.ini"), QSettings.Format.IniFormat))
    principal.definir_projeto(projeto)
    janela = principal.abrir_interacao_solo()
    painel = janela.elementos

    def capturar(nome):
        app.processEvents()
        janela.grab().save(os.path.join(saida, nome + ".png"))

    def escolher(campo, dado):
        campo.setCurrentIndex(campo.findData(dado))
        campo.activated.emit(campo.currentIndex())
    capturar("1-fundacoes-e-solo")
    ids = [f.id for f in painel.fundacoes]
    painel.escolher(ids[0])
    painel.escolher(ids[1], acrescentar=True)
    t = time.perf_counter()
    escolher(painel.sondagem, pav.sondagens[1].id)
    print(f"sondagem trocada em {1000 * (time.perf_counter() - t):.0f} ms", flush=True)
    # no furo escolhido, linhas diferentes para cada tipo na mesma camada (SE.7e)
    for aba, nome, escolhas in ((0, "sapatas", ("Areia compacta", "")), (1, "tubuloes", ("Areia medianamente compacta", "Areia compacta", "")),
                                (2, "estacas", ("Silte arenoso", "", "Areia compacta"))):
        painel.aba.setCurrentIndex(aba)
        for k, linha in enumerate(escolhas):
            if linha:
                escolher(painel.camadas.cellWidget(1, 4 + k), linha)
        capturar(f"2-linhas-{nome}")
    janela.botao_processar.click()
    print(janela.estado.text(), flush=True)
    capturar("3-resultados")
    print(janela.gravar_relatorio(os.path.join(saida, "relatorio.pdf")), "folhas", flush=True)
    janela.paginas.setCurrentWidget(painel)
    tema.definir_tema("escuro")
    aplicar_tema(app)
    painel.atualizar()
    capturar("4-escuro")
    os._exit(0)
