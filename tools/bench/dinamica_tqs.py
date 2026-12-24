"""DIN.5 (D-2761): o que a análise dinâmica do TQS gravou na pasta ESPACIAL do edifício: massa, modos do pórtico de serviço
(PORTELS.Lst), ξ de cada caso de vento (PORTELS.FdV: nº de casos, 2 e um par X, Y por caso, em float) e a aceleração de
pico em X e Y (PORTELSAnm.<caso>.LST). Para montar: `ed.model.structuralDynamicsAnalysis = 1` antes de processar.

Uso: python -m tools.bench.dinamica_tqs <pasta do edifício no TQS>
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path


def ler(pasta) -> dict:
    esp = Path(pasta) / "ESPACIAL"
    linhas = (esp / "PORTELS.Lst").read_text(encoding="cp1252", errors="replace").splitlines()
    i = next(k for k, t in enumerate(linhas) if "Massa da Estrutura" in t)
    j = next(k for k, t in enumerate(linhas) if "Modos de Vibracao" in t)
    freq = []
    for t in linhas[j + 2:]:
        p = t.split()
        if len(p) != 5:
            break
        freq.append(float(p[2]))
    b = (esp / "PORTELS.FdV").read_bytes()
    n, m = struct.unpack_from("<2i", b)
    v = struct.unpack_from(f"<{n * m}f", b, 8)
    acel = {}
    for arq in sorted(esp.glob("PORTELSAnm.*.LST")):
        nos = [tuple(map(float, t.split()[1:3])) for t in arq.read_text(encoding="cp1252").splitlines()[1:] if t.strip()]
        acel[arq.name.split(".")[1]] = tuple(max(abs(a[k]) for a in nos) for k in (0, 1))
    return {"massa": float(linhas[i + 2].split()[0]), "frequencias": freq, "xi": [v[k * m:(k + 1) * m] for k in range(n)],
            "aceleracoes": acel}


if __name__ == "__main__":
    d = ler(sys.argv[1])
    print(f"massa {d['massa']:.1f} t; frequências (Hz): {', '.join(f'{f:.3f}' for f in d['frequencias'])}")
    for (caso, a), xi in zip(d["aceleracoes"].items(), d["xi"]):
        print(f"caso {caso}: ξ X {xi[0]:.4f} Y {xi[1]:.4f}; aceleração X {a[0]:.4f} Y {a[1]:.4f} m/s²")
