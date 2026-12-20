"""Telas iguais pixel a pixel de UMA janela antes × depois de uma mudança só de montagem (frente JA, 20/12/2026):
monta a janela sobre a janela principal com a obra aberta (mesma folha de estilos e pai do uso real), mostra e grava
uma captura da janela inteira em cada aba de cada QTabWidget dela (e uma de abertura). Rodar no commit de antes e no
de depois com pastas diferentes e comparar com `comparar <pasta_a> <pasta_b>`.

Uso: xvfb-run -a -s "-screen 0 1920x1080x24" python telas_iguais_janela.py <raiz> <obra.estr> <modulo:Classe>
         "<expressão com C, p, ed, pai>" <pasta>
     python telas_iguais_janela.py comparar <pasta_a> <pasta_b>
Ex.: ... estructo_ui.janelas.edificio:JanelaEdificio "C(ed, pai, p)" /tmp/antes"""
import os, sys


def comparar(a, b):
    from PySide6.QtGui import QImage
    nomes = sorted(set(os.listdir(a)) | set(os.listdir(b)))
    diferentes = 0
    for n in nomes:
        ia, ib = QImage(os.path.join(a, n)), QImage(os.path.join(b, n))
        if ia.isNull() or ib.isNull():
            print(f"{n}: falta em {'a' if ia.isNull() else 'b'}"); diferentes += 1; continue
        if ia.size() != ib.size():
            print(f"{n}: tamanho {ia.width()}x{ia.height()} × {ib.width()}x{ib.height()}"); diferentes += 1; continue
        ia = ia.convertToFormat(QImage.Format.Format_RGB32); ib = ib.convertToFormat(QImage.Format.Format_RGB32)
        iguais = ia == ib
        print(f"{n}: {'igual' if iguais else 'DIFERENTE'}")
        diferentes += not iguais
    print(f"{len(nomes)} capturas, {diferentes} diferentes")
    return diferentes


if __name__ == "__main__" and sys.argv[1] == "comparar":
    sys.exit(1 if comparar(sys.argv[2], sys.argv[3]) else 0)

if __name__ == "__main__":
    RAIZ, ARQ, ALVO, EXPR, PASTA = sys.argv[1:6]
    sys.path.insert(0, RAIZ); os.chdir(RAIZ)
    os.environ.setdefault("ESTRUCTO_SEM_VIGIA", "1")
    os.environ.setdefault("ESTRUCTO_PREPARO_FOLHAS", "0")
    import importlib, time
    from PySide6.QtCore import QEvent, QEventLoop
    from PySide6.QtWidgets import QApplication, QTabWidget
    app = QApplication.instance() or QApplication([])
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app, "claro")
    from estructo.modelo import arquivo
    from estructo_ui.janela_principal import JanelaPrincipal

    def bombear(ms):
        fim = time.perf_counter() + ms / 1000
        while time.perf_counter() < fim:
            app.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 5)
            app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
            time.sleep(0.002)

    os.makedirs(PASTA, exist_ok=True)
    p = arquivo.abrir(ARQ); ed = p.edificios[0]
    pai = JanelaPrincipal(); pai.resize(1600, 900); pai.show(); app.processEvents()
    pai.definir_projeto(p, ARQ); bombear(1500)
    mod, cls = ALVO.split(":"); C = getattr(importlib.import_module(mod), cls)
    j = eval(EXPR)
    j.show(); bombear(1500)
    j.grab().save(os.path.join(PASTA, "00-abertura.png"))
    for k, abas in enumerate(j.findChildren(QTabWidget)):
        if not abas.isVisible():
            continue
        for i in range(abas.count()):
            abas.setCurrentIndex(i); bombear(400)
            nome = "".join(c if c.isalnum() else "_" for c in abas.tabText(i))
            j.grab().save(os.path.join(PASTA, f"{k:02d}-{i:02d}-{nome}.png"))
    print(f"capturas em {PASTA}: {len(os.listdir(PASTA))}")
    os._exit(0)
