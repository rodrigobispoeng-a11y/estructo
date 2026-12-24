"""SE.9: molas das estacas (CRV e CRH nó a nó) do motor × as da listagem do SISEs.

    python tools/bench/placar_sises_estacas.py <pasta com SESTCRVH.LST e SONDAGEM.DAT> [--indeslocavel 100]

As listagens ficam fora do repositório (`/mnt/project-files/estructo/sises/`). Alcance: uma sondagem, blocos sem efeito de grupo e solo
com E e ν pelas faixas do NSPT. K e α de cada camada saem da própria sondagem.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from estructo.fundacoes.estacas.calculadora import CamadaSolo                  # noqa: E402
from estructo.fundacoes.estacas.fundacalc import parametros as pm              # noqa: E402
from estructo.fundacoes.interacao import padrao, profundas                     # noqa: E402
from estructo.fundacoes.interacao.perfis import Perfil                         # noqa: E402

TF = 9.80665
TIPOS = {"STRAUSS": pm.STRAUSS, "PRÉ-MOLDADA": pm.PM_CIRCULAR, "HÉLICE": pm.HELICE, "RAIZ": pm.RAIZ, "FRANKI": pm.FRANKI}


def ler_sondagem(arquivo: Path, par) -> Perfil:
    """O primeiro furo. Cada camada vira uma cópia da areia ou da argila com o K e o α dela."""
    linhas = arquivo.read_text(encoding="latin1").splitlines()
    if int(linhas[0].split(",")[0]) != 1:
        sys.exit("O placar lê só o arquivo com uma sondagem.")
    spt = [float(v) for v in linhas[2].split(",") if v.strip()]
    camadas = []
    for i, linha in enumerate(linhas[3:], 3):
        m = re.match(r'"([^"]*)" *, *([\d.]+), *([\d.]+), *\d', linha)
        if not m:
            continue
        _codigo, k, alfa = (float(v) for v in linhas[i + 3].split(",")[:3])
        base = "Areia" if m[1].startswith("AREIA") else "Argila"
        nome = f"{base} {len(camadas) + 1}"
        par.solos[nome] = {**par.solos[base], "K": k * TF / 1000.0, "alfa": alfa * 100.0}
        for tabela in (par.alfa_tx, par.C):
            if base in tabela:
                tabela[nome] = tabela[base]
        camadas.append(CamadaSolo(float(m[2]), float(m[3]), nome))
    return Perfil("SP", tuple(camadas), tuple((i + 1.0, n) for i, n in enumerate(spt)))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta", type=Path)
    ap.add_argument("--indeslocavel", type=float, default=100.0, help="m, abaixo da boca do furo")
    a = ap.parse_args()
    maior = {"CRV": 0.0, "CRH": 0.0}
    for bloco in (a.pasta / "SESTCRVH.LST").read_text(encoding="latin1").split("NomeBloco=")[1:]:
        d, topo, ponta = (float(v) for v in re.search(
            r"DiamFuste:\s*([\d.]+).*?CotaArrasam \[m\]\s+(-?[\d.]+)\s+CotaAssentam \[m\]\s+(-?[\d.]+)", bloco).groups())
        d /= 100.0
        tipo = next(t for nome, t in TIPOS.items() if nome in bloco)
        par = padrao.parametros(d)
        perfil = ler_sondagem(a.pasta / "SONDAGEM.DAT", par)
        par.indeslocavel_m = a.indeslocavel + ponta
        for estaca in bloco.split("ESTACA:")[1:]:
            carga = float(re.search(r"Topo\):\s+([\d.]+)", estaca)[1])
            nos = [[float(v) for v in x.split()] for x in estaca.splitlines() if re.match(r"\s+\d+\s+[\d.]+\s+0\.\d+\s+-", x)]
            [e] = profundas.estacas_do_grupo(perfil, tipo, d, -topo, topo - ponta, [(0.0, 0.0)], carga * TF, par=par)
            print(f"\n{bloco.split()[0]}, {carga:.0f} tf: recalque {100 * e.recalque:.3f} cm")
            for no, x in zip(e.fuste.nos[1:], nos):
                for nome, nosso, dele in (("CRV", no.kz, x[-2]), ("CRH", no.kh, x[-1])):
                    dif = nosso / TF / dele - 1.0
                    maior[nome] = max(maior[nome], abs(dif))
                    print(f"  {x[3]:7.2f} m  {nome} {nosso / TF:9.1f} × {dele:9.1f} tf/m  {dif:+.1%}", end="")
                print()
    print("\nmaior diferença: " + ", ".join(f"{k} {v:.1%}" for k, v in maior.items()))


if __name__ == "__main__":
    main()
