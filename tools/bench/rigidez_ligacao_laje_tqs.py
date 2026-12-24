"""Rigidez da ligação P1 da laje no pilar no Modelo VI do TQS, medida nos resultados (VI.11d2s10, D-2628, 23/12/2026).

Em cada ligação da laje do FOR<nnnn>MSE.GRE (barra RIGID de 0,10 m com inércia própria, do nó da laje ao nó do pilar):
k = M/Δθ, com M da reação do nó da laje no FOR<nnnn>M.RSX (em eixos locais: a 5.ª componente é o momento em torno da
ligação) e Δθ = giro do nó da laje menos o do pilar no FOR<nnnn>.RSX do pórtico, em torno da ligação. Só leitura.

    python tools/bench/rigidez_ligacao_laje_tqs.py <pasta do edifício> <pasta da planta> <nº da planta> <cota em m>

Ex.: ... EST-OP-TRANS-16 Cobertura 8 57. Dados das obras ficam fora do repositório."""
from __future__ import annotations

import re
import statistics
import struct
import sys
from pathlib import Path

import numpy as np

CASOS_VTN = (9, 10, 11)              # PP, permanentes e acidentais «- VTN» (índices a partir de 0)


def _bloco(linhas: list[str], chave: str) -> list[str]:
    i = next(k for k, t in enumerate(linhas) if t.startswith(chave))
    return linhas[i + 1:i + 1 + int(linhas[i].split()[1])]


def _nos(linhas, n):
    return {int(p[0]): tuple(float(v) for v in p[1:1 + n]) for p in (t.split() for t in _bloco(linhas, "NOS"))}


class _RSX:
    """Nós (6 valores) e apoios (6 valores) por caso de um .RSX de 6 graus de liberdade."""

    def __init__(self, arquivo: Path) -> None:
        self.d = arquivo.read_bytes()
        h = struct.unpack_from("<15i", self.d, 0)
        self.nn, self.nb, self.na = h[1], h[2], h[4]

    def caso(self, c: int):
        o = 60 + c * (self.nn * 48 + self.nb * 96 + self.na * 48)
        nos = np.frombuffer(self.d, "<f8", self.nn * 6, o).reshape(-1, 6)
        return nos, np.frombuffer(self.d, "<f8", self.na * 6, o + self.nn * 48 + self.nb * 96).reshape(-1, 6)


def main(argv: list[str]) -> None:
    raiz, planta, numero, cota = Path(argv[0]), argv[1], int(argv[2]), float(argv[3])
    base = raiz / planta / f"FOR{numero:04d}"
    grelha = Path(f"{base}M.GRE").read_text(encoding="cp850").splitlines()
    mse = Path(f"{base}MSE.GRE").read_text(encoding="cp850").splitlines()
    apoios = [int(re.match(r"\s*(\d+)", t)[1]) for t in _bloco(grelha, "RESTRICOES")]
    ordem = {n: k for k, n in enumerate(apoios)}
    nos = _nos(mse, 2)
    porto = _nos((raiz / "ESPACIAL" / "FOR0001.POR").read_text(encoding="cp850", errors="replace").splitlines(), 3)
    rsx, rsx_p = _RSX(Path(f"{base}M.RSX")), _RSX(raiz / "ESPACIAL" / "FOR0001.RSX")
    medidas: dict[str, list[tuple[float, str]]] = {}
    for c in CASOS_VTN:
        (u, r), (v, _r) = rsx.caso(c), rsx_p.caso(c)
        for t in _bloco(mse, "BARRAS"):
            p = t.split()
            # material 2 = RIGID; a ligação da laje traz I, I, I/100, I/100 e o comprimento fictício no fim
            if p[3] != "2" or len(p) <= 25 or p[-7] == "000000" or float(p[-7]) <= 0.0:
                continue
            m, centro = int(p[1]), nos[int(p[2])]
            fim = [k for k, q in enumerate(p) if q == "000000"][1]
            ponta = np.add(centro, (float(p[fim - 5]), float(p[fim - 4])))
            w = (ponta - np.array(nos[m])) / 0.10
            pilar = next((k for k, q in porto.items() if abs(q[2] - cota) < 0.01
                          and abs(q[0] - centro[0]) < 0.002 and abs(q[1] - centro[1]) < 0.002), None)
            if m not in ordem or pilar is None:
                continue
            giro = float((u[m - 1][3:5] - v[pilar - 1][3:5]) @ w)
            if abs(giro) > 1e-6:
                medidas.setdefault(p[-9], []).append((abs(r[ordem[m]][4] / giro), p[0]))
    for inercia, lista in medidas.items():
        k = [x for x, _b in lista]
        print(f"I {inercia}: {len({b for _x, b in lista})} ligações, k = {statistics.median(k):.1f} tf·m/rad "
              f"({min(k):.1f} a {max(k):.1f})")


if __name__ == "__main__":
    main(sys.argv[1:])
