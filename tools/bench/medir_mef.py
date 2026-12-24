"""MF.4: tempos da calculadora de elementos finitos: abrir, calcular, trocar o que se vê, girar, mover e capturar.

Uso: python tools/bench/medir_mef.py [malha em m, padrão 0,10] (Windows, ou xvfb-run no Linux, onde o desenho é por
software). «conta» é o Python até pedir o desenho; «quadro» inclui o desenho do OpenGL.
"""
from __future__ import annotations

import pickle
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from PySide6.QtWidgets import QApplication  # noqa: E402


def ms(f, n: int = 1) -> tuple[float, float]:
    """Mediana e pior de `n` execuções, em ms."""
    t = []
    for k in range(n):
        a = time.perf_counter()
        f(k)
        t.append((time.perf_counter() - a) * 1e3)
    return statistics.median(t), max(t)


def main() -> None:
    malha = float(sys.argv[1].replace(",", ".")) if len(sys.argv) > 1 else 0.10
    app = QApplication(sys.argv)
    from estructo.mef import exemplos as ex
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    a = time.perf_counter()
    from estructo_ui.mef.janela import CalculadoraMEF
    b = time.perf_counter()
    j = CalculadoraMEF()
    j.show()
    app.processEvents()
    print(f"abrir: import {(b - a) * 1e3:.0f} ms, janela {(time.perf_counter() - b) * 1e3:.0f} ms")
    for nome, f in (("viga-parede", ex.viga_parede), ("edifício 3D", ex.nucleo)):
        m = f()
        m.malha.tamanho = malha
        j._salvo = pickle.dumps(j.modelo)                     # sem a pergunta de salvar
        linha = {}

        def medir(rotulo, g, n=1):
            linha[rotulo] = ms(lambda k: (g(k), app.processEvents()), n)
        medir("abrir modelo", lambda k: j.abrir_modelo(m))
        medir("editar (desfazível)", lambda k: j.editar(lambda x: setattr(x.pontos[0], "x", x.pontos[0].x)), 5)
        v = j.vista_livre if j.vista_livre.isVisible() else j.vista_plano
        alvo = v.na_janela(v._xyz[:1])[0]
        linha["captura (conta)"] = ms(lambda k: v.capturar(alvo[0] + k % 7, alvo[1]), 50)
        medir("Calcular", lambda k: j.calcular())
        r = j.resultado
        nomes = r.nomes()
        medir("trocar combinação", lambda k: j.pg_resultados.nome.setCurrentText(nomes[k % len(nomes)]), 10)
        cb = j.pg_resultados.grandeza
        linha["trocar combinação (conta)"] = ms(lambda k: j.pg_resultados.nome.setCurrentText(nomes[k % len(nomes)]), 10)
        medir("trocar grandeza", lambda k: cb.setCurrentIndex(k % cb.count()), 10)
        cb.setCurrentIndex(1)
        w, h = v.janela.GetSize()
        v.apertar("e" if v is j.vista_livre else "m", w / 2, h / 2)
        linha["quadro parado"] = ms(lambda k: v.janela.Render(), 10)
        medir("girar ou mover (quadro)", lambda k: v.mover(w / 2 + 2 * k, h / 2 + k), 60)
        linha["girar ou mover (conta)"] = ms(lambda k: v.mover(w / 2 + 2 * k, h / 2), 60)
        v.soltar(w / 2, h / 2)
        medir("aproximar (quadro)", lambda k: v.rodar(1 if k % 2 else -1, w / 2, h / 2), 20)
        linha["leitura no clique (conta)"] = ms(lambda k: v.ler(w / 2, h / 2), 5)
        print(f"\n{nome}: {len(r.malha.nos)} nós, {len(r.malha.quads)} elementos de área")
        for k, (med, pior) in linha.items():
            print(f"  {k:28s} {med:8.1f} ms  (pior {pior:.1f})")
    j._salvo = pickle.dumps(j.modelo)
    j.close()


if __name__ == "__main__":
    main()
