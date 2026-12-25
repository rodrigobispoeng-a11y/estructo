"""R.13: levantamento e capturas da faixa de botões (ribbon) no edifício-exemplo.

faixa_botoes.py <pasta de saída> [largura=1920] [etapa,etapa…]
(janela real: xvfb-run -s "-screen 0 1920x1080x24", QT_QPA_PLATFORM=xcb)

Por etapa e aba imprime: comandos prontos/total, largura usada, sobra e grupos recolhidos; a linha com «!» é a aba com
grupo recolhido apesar de caber mais algum, ou sem nenhum comando pronto. Com etapas (ou «todas») grava a captura da
faixa de cada aba delas."""
import os
import sys
import time

if __name__ == "__main__":
    raiz = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    sys.path.insert(0, raiz)
    saida = sys.argv[1]
    largura = int(sys.argv[2]) if len(sys.argv) > 2 else 1920
    pedidas = sys.argv[3] if len(sys.argv) > 3 else ""
    os.makedirs(saida, exist_ok=True)
    from PySide6.QtWidgets import QApplication

    from estructo.modelo import arquivo
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.ribbon import ETAPAS, _Grupo
    from estructo_ui.tema.qt import aplicar_tema
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)

    def rodar(segundos=0.15):
        fim = time.monotonic() + segundos
        while time.monotonic() < fim:
            app.processEvents()
            time.sleep(0.005)

    j = JanelaPrincipal()
    j.setGeometry(0, 0, largura, 1040 if largura >= 1900 else 728)
    j.show()
    j.definir_projeto(arquivo.abrir(os.path.join(raiz, "exemplos", "Edificio-exemplo-completo.estr")))
    ed = j.projeto.edificios[0]
    j.abrir_modelador(("pavimento", ed.id, ed.pavimentos[1].id))
    rodar(1.5)
    r = j.ribbon
    for etapa in ETAPAS:
        j.trocar_etapa(etapa.numero)
        rodar()
        gravar = pedidas == "todas" or str(etapa.numero) in pedidas.split(",")
        print(f"== {etapa.numero} {etapa.nome}: abre em «{r.tabText(r.currentIndex())}»")
        for i in range(r.count()):
            r.setCurrentIndex(i)
            rodar(0.08)
            grupos = [g for g in r.currentWidget().findChildren(_Grupo) if not g.isHidden()]
            ids = [k for g in grupos for k in g.botoes]
            prontos = sum(1 for k in ids if r.implementado(k))
            usada = max((g.geometry().right() for g in grupos), default=0)
            sobra = r.width() - usada
            nome = {g: g.objectName().split("_", 1)[1] for g in grupos}
            recolhidos = [(nome[g], g.larguras()[1] - g.larguras()[2]) for g in grupos if g.recolhido]
            icones = [nome[g] for g in grupos if g.compacto and not g.recolhido]
            aviso = "!" if not prontos or any(falta <= sobra for _n, falta in recolhidos) else " "
            print(f"{aviso} {r.tabText(i):24s} prontos {prontos:2d}/{len(ids):2d}  usada {usada:4d}  sobra {sobra:4d}  "
                  f"só ícones {icones}  recolhidos {[f'{n} (+{f})' for n, f in recolhidos]}")
            if gravar:
                r.grab().save(os.path.join(saida, f"faixa-{largura}-{etapa.numero:02d}-{i}.png"))
        if gravar:
            r.setCurrentIndex(0)
            rodar()
            j.grab().save(os.path.join(saida, f"tela-{largura}-{etapa.numero:02d}.png"))
    j.trocar_etapa(2)
    rodar()
    tempos = []
    for _ in range(20):
        t = time.perf_counter()
        r.ajustar_grupos()
        tempos.append(1000 * (time.perf_counter() - t))
    print(f"ajuste da aba Modelo: mediana {sorted(tempos)[10]:.1f} ms")
    sys.stdout.flush()
    os._exit(0)
