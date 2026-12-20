"""1ª vez de cada símbolo de texto e 1ª montagem de uma calculadora num processo novo (frente JA, 20/12/2026).

No notebook a 1ª abertura da calculadora de viga levava ~1,0 s com o disco quente (construtor a frio 1,1 s, sem obra)
e a 2ª ~12 ms; na nuvem o construtor leva ~0,15 s. Hipótese: a 1ª vez que o Qt do Windows desenha ou mede um
caractere fora da fonte da tela (⬡ ⤓ ▦ ⟲ ⫽ ⊓ ✓ ≈ ⚙) procura outra fonte que o tenha (fallback do DirectWrite).

Uso: python fontes_primeira_vez.py <raiz> [ordem=simbolos,viga]
  ordem «simbolos,viga»: mede cada símbolo (QFontMetrics.horizontalAdvance na fonte da tela e um QLabel mostrado) e
  depois o construtor e o show da calculadora de viga; «viga,simbolos» faz o contrário. Cada ordem num processo novo.
Variáveis: AQUECER=1 roda antes o `estructo_ui.aquecer_fontes` (JA.24) e espera a linha dele; PERFIL=1 perfila (cProfile, sem outras linhas no processo) a 1ª montagem; CLASSE=<modulo:Classe> troca a calculadora (padrão estructo_ui.janelas.calculadora_viga:JanelaCalculadoraViga).
"""
import importlib, os, sys, time
RAIZ = sys.argv[1]
ORDEM = (sys.argv[2] if len(sys.argv) > 2 else "simbolos,viga").split(",")
sys.path.insert(0, RAIZ); os.chdir(RAIZ)
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QApplication, QLabel
app = QApplication.instance() or QApplication([])
from estructo_ui.tema.qt import aplicar_tema
aplicar_tema(app, "claro")
SIMBOLOS = ("abc", "Çã", "⚙", "≈", "⫽⫽", "✓", "⬡", "⤓", "▦", "⟲", "⊓", "Ø", "θ", "→", "·", "…")


def ms(t):
    return round((time.perf_counter() - t) * 1000, 1)


def simbolos():
    fm = QFontMetrics(app.font())
    for s in SIMBOLOS:
        t = time.perf_counter()
        fm.horizontalAdvance(s)
        medir = ms(t)
        t = time.perf_counter()
        r = QLabel(s); r.show(); app.processEvents(); r.close(); r.deleteLater()
        print(f"  símbolo {s!r}: medir {medir} ms, rótulo mostrado {ms(t)} ms", flush=True)


def viga():
    mod, cls = os.environ.get("CLASSE", "estructo_ui.janelas.calculadora_viga:JanelaCalculadoraViga").split(":")
    t = time.perf_counter()
    C = getattr(importlib.import_module(mod), cls)
    print(f"  import {ms(t)} ms", flush=True)
    for k in (1, 2):
        perfil = None
        if os.environ.get("PERFIL") and k == 1:
            import cProfile
            perfil = cProfile.Profile(); perfil.enable()
        t = time.perf_counter()
        j = C(None)
        ctor = ms(t)
        if perfil:
            perfil.disable()
            import pstats
            pstats.Stats(perfil).sort_stats("tottime").print_stats(30)
        t = time.perf_counter()
        j.show(); app.processEvents()
        print(f"  {cls} {k}ª: construtor {ctor} ms, show {ms(t)} ms", flush=True)
        j.close(); j.deleteLater(); app.processEvents()


if os.environ.get("AQUECER"):
    from estructo_ui import aquecer_fontes
    t = time.perf_counter()
    aquecer_fontes.iniciar().join()
    print(f"aquecer_fontes (linha de fundo): {ms(t)} ms", flush=True)
for parte in ORDEM:
    print(parte, flush=True)
    {"simbolos": simbolos, "viga": viga}[parte]()
