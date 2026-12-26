"""Área, torção e inércias que o TQS usou nas barras de um superelemento, tiradas das forças e dos deslocamentos do RSX dele, e não só da
seção gravada no .GRE (D-3879: foi assim que se viu que as transversais do lance da escada giram com ele). Só leitura.

    python tools/bench/rigidez_barras_rsx.py PASTA/FOR0004MSE.GRE PASTA/FOR0004MSEE1p01.RSX --caso 4 --secoes 6,8 [--girar]

Por seção e direção: A, J·G/E, a inércia no plano da laje (no plano) e a normal a ela (vertical), com o erro do ajuste, ao lado das colunas do .GRE.
`--girar`: em barra com carga vertical própria, os eixos saem da direção do peso nos eixos locais (M_z / M_y); sem isso, o eixo forte é horizontal. Erro grande sem
`--girar` e pequeno com ele quer dizer seção girada. A carga distribuída da barra entra no erro da flexão. Os arquivos são do material privado.
"""
from __future__ import annotations

import argparse
import struct
from pathlib import Path

import numpy as np

CABECALHO = 60


def ler(gre: Path, rsx: Path, caso: int):
    """(nós, barras, seções, deslocamentos, forças, E em tf/m²) do caso (1 = o primeiro)."""
    linhas = gre.read_text("latin1").splitlines()

    def bloco(chave):
        i = next(k for k, ln in enumerate(linhas) if ln.startswith(chave))
        return [ln.split() for ln in linhas[i + 1:i + 1 + int(linhas[i].split()[1])]]
    nos = {int(a[0]): np.array([float(v) for v in a[1:4]]) for a in bloco("NOS")}
    barras, secoes = bloco("BARRAS"), {a[0]: a for a in bloco("SECOES")}
    e = float(next(a for a in bloco("MATERIAIS") if a[1] != "RIGID")[3])
    dados = rsx.read_bytes()
    h = struct.unpack_from("<15i", dados, 0)
    n_nos, n_barras, inicio = h[1], h[2], CABECALHO + (caso - 1) * sum(h[11:14])
    if n_barras != len(barras) or h[7:9] != (48, 96):
        raise SystemExit(f"o RSX não é o deste .GRE: {h}")
    desl = np.frombuffer(dados, "<f8", n_nos * 6, inicio).reshape(n_nos, 6)
    forcas = np.frombuffer(dados, "<f8", n_barras * 12, inicio + h[11]).reshape(n_barras, 12)
    return nos, barras, secoes, desl, forcas, e


def ajustar(dados, secao: str, eixo: int, girar: bool) -> dict | None:
    nos, barras, _s, desl, forcas, e = dados
    axial, torcao, flexao = [], [], ([], [])
    for b, f in zip(barras, forcas):
        if b[4] != secao or b[6] != "000000":
            continue
        i, j = int(b[1]), int(b[2])
        v = nos[j] - nos[i]
        c = float(np.linalg.norm(v))
        if c < 1e-6 or abs(v[2]) > 0.9 * c or abs(v[eixo]) < abs(v[1 - eixo]):
            continue
        x = v / c
        y = np.cross((0.0, 0.0, 1.0), x)
        y /= np.linalg.norm(y)
        z = np.cross(x, y)
        if girar:
            g = -np.arctan2(f[5] + f[11] - f[1] * c, f[4] + f[10] + f[2] * c)
            y, z = y * np.cos(g) + z * np.sin(g), z * np.cos(g) - y * np.sin(g)
        r = np.array([x, y, z])
        (di, gi), (dj, gj) = ((r @ desl[k - 1][:3], r @ desl[k - 1][3:]) for k in (i, j))
        axial.append((f[0] * c, di[0] - dj[0]))
        torcao.append((f[3] * c, gi[0] - gj[0]))
        for q, (corte, m, w0, w1, t0, t1) in zip(flexao, ((f[1], f[5], di[1], dj[1], gi[2], gj[2]), (f[2], -f[4], di[2], dj[2], -gi[1], -gj[1]))):
            q += [(-m * c + corte * c * c / 2, t1 - t0), (-m * c * c / 2 + corte * c ** 3 / 6, w1 - w0 - t0 * c)]
    if not axial:
        return None

    def rigidez(pares):
        a, d = np.array(pares).T
        k = float(a @ d / (a @ a)) if a @ a else 0.0
        return (1.0 / k / e if k else float("nan")), float(np.abs(k * a - d).max() / max(np.abs(d).max(), 1e-30))
    return {"barras": len(axial), "A": rigidez(axial), "J·G/E": rigidez(torcao), "I no plano": rigidez(flexao[0]), "I vertical": rigidez(flexao[1])}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("gre", type=Path)
    ap.add_argument("rsx", type=Path)
    ap.add_argument("--caso", type=int, default=1)
    ap.add_argument("--secoes", required=True)
    ap.add_argument("--girar", action="store_true")
    a = ap.parse_args(argv)
    dados = ler(a.gre, a.rsx, a.caso)
    for s in a.secoes.split(","):
        for nome, eixo in (("x", 0), ("y", 1)):
            r = ajustar(dados, s, eixo, a.girar)
            if r:
                print(f"seção {s} em {nome}: {r.pop('barras')} barras;", "; ".join(f"{k} {v:.4g} (erro {er:.0e})" for k, (v, er) in r.items()),
                      "| .GRE", *dados[2][s][1:7])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
