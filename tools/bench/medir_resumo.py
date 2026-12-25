"""R.14: tempo de abrir o Resumo estrutural na janela de Relatórios e o SHA-256 da página e da chave do modelo (iguais
antes e depois de uma mudança que só acelera).

medir_resumo.py <raiz do repo> <resultado.pkl>

`resultado.pkl`: o (projeto, resultado) guardado por `capturar_r8.py`. Com QT_QPA_PLATFORM=offscreen."""
import hashlib
import os
import pickle
import sys
import time

if __name__ == "__main__":
    raiz, guardado = sys.argv[1:3]
    sys.path.insert(0, raiz)
    os.chdir(raiz)
    sys.setrecursionlimit(20000)
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo import memoria_global as mg
    from estructo import relatorios_resultados as rr
    from estructo import resumo_estrutural as re_
    from estructo_ui.janelas.relatorio_global import JanelaRelatorioGlobal
    with open(guardado, "rb") as f:
        projeto, resultado = pickle.load(f)
    edificio = projeto.edificios[0]
    ctx = rr.Contexto(edificio, resultado, projeto=projeto)
    janela = JanelaRelatorioGlobal([], contexto=ctx)
    janela.resize(1280, 900)
    janela.show()
    app.processEvents()

    def abrir(rotulo):
        for _ in range(3):
            janela.ir("inicio")
            app.processEvents()
            t = time.perf_counter()
            janela.ir("resumo")
            app.processEvents()
            print(rotulo, f"{time.perf_counter() - t:.2f} s", flush=True)

    abrir("sem as flechas calculadas:")
    print("falhas:", re_.calcular_o_que_falta(ctx))
    abrir("com estabilidade e flechas:")
    for nome, dados in (("página", re_.pagina(ctx).encode()), ("chave", mg.conteudo_do_modelo(projeto, edificio))):
        print(nome, hashlib.sha256(dados).hexdigest())
    sys.stdout.flush()
    os._exit(0)
