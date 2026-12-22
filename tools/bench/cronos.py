"""Cronômetros por função (sem cProfile, que derruba o PySide aqui). importar e chamar instalar()."""
import time, functools, importlib, collections
T = collections.Counter(); N = collections.Counter()
def _envolver(mod, nome, rot):
    obj = mod
    partes = nome.split('.')
    for p in partes[:-1]: obj = getattr(obj, p)
    orig = getattr(obj, partes[-1])
    @functools.wraps(orig)
    def f(*a, **k):
        t = time.perf_counter()
        try: return orig(*a, **k)
        finally: T[rot] += time.perf_counter() - t; N[rot] += 1
    setattr(obj, partes[-1], f)
def instalar(alvos):
    for modnome, nome in alvos:
        _envolver(importlib.import_module(modnome), nome, f"{modnome.split('.')[-1]}.{nome}")
def relatorio(zerar=True):
    s = "; ".join(f"{k}={1000*v:.0f}ms×{N[k]}" for k, v in T.most_common(14))
    if zerar: T.clear(); N.clear()
    return s
