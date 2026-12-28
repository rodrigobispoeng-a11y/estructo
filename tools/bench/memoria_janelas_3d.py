"""Memória que as janelas 3D deixam depois de fechadas (27/12/2026, calculadora de ligação metálica).

    xvfb-run -a -s "-screen 0 1920x1200x24" env QT_QPA_PLATFORM=xcb PYTHONPATH=. python tools/bench/memoria_janelas_3d.py [vezes]
    ... python tools/bench/memoria_janelas_3d.py vistas

Sem nada, abre a janela principal e, `vezes` (4), abre a calculadora pelo comando do botão, calcula a ligação de entrada e a
fecha como o usuário. Cada linha: memória do processo com ela aberta e fechada, a que sobra depois de pedir ao Linux a
memória já livre (`malloc_trim`, o que está mesmo em uso) e o que continuou vivo. `vistas` abre e fecha cada vista 3D uma vez e
diz se ela saiu da memória. Funciona com a tela de verdade e com QT_QPA_PLATFORM=offscreen (como nos testes)."""
import ctypes
import gc
import sys
import weakref

import psutil
import shiboken6
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication

PROCESSO = psutil.Process()


def mb() -> int:
    return round(PROCESSO.memory_info().rss / 2**20)


def devolver_ao_sistema() -> None:
    if sys.platform.startswith("linux"):
        ctypes.CDLL("libc.so.6").malloc_trim(0)


def assentar(app) -> None:
    """O Qt apaga as janelas fechadas, e o coletor do Python desfaz os ciclos que vê."""
    for _ in range(4):
        app.processEvents()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    gc.collect()


def calculadora(app, vezes: int) -> None:
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    j.show()
    assentar(app)
    devolver_ao_sistema()
    print(f"programa aberto: {mb()} MB")
    for k in range(vezes):
        j.registro.executar("calculadora.ligacao_metalica")
        c = j._calculadora_ligacao_metalica  # noqa: SLF001
        assentar(app)
        assert c.calcular(), c.erro.text()
        assentar(app)
        aberta = mb()
        vivos = {"janela": weakref.ref(c), "vista": weakref.ref(c.vista), "resultado": weakref.ref(c.resultado)}
        c.close()
        del c
        assentar(app)
        fechada = mb()
        devolver_ao_sistema()
        print(f"{k + 1}: aberta {aberta}, fechada {fechada}, em uso {mb()} MB; ficou vivo: "
              + (", ".join(n for n, r in vivos.items() if r() is not None) or "nada"), flush=True)


def vistas(app) -> None:
    from estructo_ui.blocos.campo_tensoes import Vista3DCampo
    from estructo_ui.blocos.vista3d_bloco import Vista3DBloco
    from estructo_ui.janelas.visualizador_esforcos import VistaEsforcos
    from estructo_ui.janelas.vista_ligacao import VistaLigacao
    from estructo_ui.mef.vista import LIVRE, PLANO, VistaMEF
    from estructo_ui.vista3d.widget import Vista3D
    for classe, args in ((Vista3D, ()), (VistaEsforcos, ()), (Vista3DBloco, ()), (Vista3DCampo, ()), (VistaMEF, (LIVRE,)), (VistaMEF, (PLANO,)),
                         (VistaLigacao, ())):
        v = classe(*args)
        v.show()
        assentar(app)
        ref = weakref.ref(v)
        v.close()
        v.deleteLater()
        del v
        assentar(app)
        apagada = ref() is None or not shiboken6.isValid(ref())
        print(f"{classe.__name__} {args}: {'saiu da memória' if ref() is None else 'FICOU na memória' + (' (o Qt já a apagou)' if apagada else '')}")


if __name__ == "__main__":
    aplicativo = QApplication([])
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(aplicativo, "claro")
    if sys.argv[1:] == ["vistas"]:
        vistas(aplicativo)
    else:
        calculadora(aplicativo, int(sys.argv[1]) if sys.argv[1:] else 4)
