"""SE.6: tubulões do motor × as listagens do SISEs: CRH, momentos no fuste e tensões na base.

    python tools/bench/placar_sises_tubuloes.py <pasta com SONDAGEM.DAT, CRV_TUB.LST, STUBCRVH.lst, SRESFUS.LST e SRESUMOSAP.LST>

As listagens ficam fora do repositório (`/mnt/project-files/estructo/sises/`). As cargas são as da cabeça na listagem, em cada caso e projeto. O CRV é o
da listagem, porque no exemplo a tensão de cada camada foi digitada; o CRH é o nosso. O da base fica fora da comparação: a referência usa n_h·z × a
área da base, e aqui o fuste segue até o fundo (D-2841). As sondagens de cada tubulão são as que a listagem cita.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from dataclasses import replace
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from placar_sises_estacas import SOLOS, TF, ler_sondagens                      # noqa: E402

from estructo.fundacoes import kv_nspt                                         # noqa: E402
from estructo.fundacoes import tubuloes as tb                                  # noqa: E402
from estructo.fundacoes.interacao import discretizada as di                    # noqa: E402
from estructo.fundacoes.interacao import padrao, perfis, profundas             # noqa: E402

NUMERO = r"(-?[\d.]+)"
ECS = 2.8e6 * TF                         # kPa, o do pórtico da referência


def ler(arquivo: Path) -> str:
    return arquivo.read_text(encoding="cp850")


def tubuloes(texto: str) -> dict[str, tuple]:
    """nome → (x, y, `Tubulao`, CRH por metro em kN/m, CRV em kN/m³)."""
    saida = {}
    for parte in re.split(r"\n(?=\s*\d+,\s*\d+,\")", texto)[1:]:
        linhas = parte.splitlines()
        nome = re.search(r'"([^"]*)"', linhas[0])[1].strip()
        x, y, df, db, topo, ponta, altura, rodape = (float(v) for v in linhas[0].split('",')[1].split(","))
        nos = [[float(v) for v in ln.split()] for ln in linhas[1:] if re.match(r"\s+\d+\s+[\d.]+\s+[\d.]+\s*$", ln)]
        saida[nome] = (x, y, tb.Tubulao(df, db, topo - ponta, altura, rodape), [n[2] * TF for n in nos], nos[-1][1] * TF)
    return saida


def fustes(texto: str) -> dict[tuple, list]:
    """(projeto, tubulão, caso) → barras de cima para baixo, com as doze forças em tf e tf·cm."""
    saida, projeto, nome, caso = defaultdict(list), "", "", 0
    for ln in texto.splitlines():
        if "fator de" in ln:
            projeto = "MIN" if "minora" in ln else "MAJ"
        elif m := re.search(r"TUBUL.O:\s+(\S+)", ln):
            nome = m[1]
        elif m := re.search(r"CASO:\s+(\d+)", ln):
            caso = int(m[1])
        elif re.match(r"\s+\d+(\s+-?[\d.]+){12}\s*$", ln):
            saida[projeto, nome, caso].append([float(v) for v in ln.split()[1:]])
    return saida


def tensoes(texto: str) -> dict[tuple, tuple[float, float]]:
    """(projeto, tubulão, caso) → (mínima, máxima) em kgf/cm²."""
    saida, caso = {}, 0
    for ln in texto.splitlines():
        if m := re.search(r"CASO\s+(\d+)\s+-", ln):
            caso = int(m[1])
        elif re.match(r"T\d+\s+\|", ln):
            pares = re.findall(rf"\|\s+{NUMERO}\s+{NUMERO}\|", ln)
            for projeto, par in zip(("MIN", "MAJ"), pares):
                saida[projeto, ln.split()[0], caso] = (float(par[0]), float(par[1]))
    return saida


def furos_citados(texto: str, furos) -> dict[str, list]:
    """tubulão → os furos que a listagem associa a ele."""
    partes = re.split(r"\n\s*T.TULO:\s+", texto)[1:]
    return {p.split()[0]: [f for f in furos if re.search(rf"^ {re.escape(f.nome)} +\(", p, re.M)] for p in partes}


def modelo(furos, x, y, t: tb.Tubulao) -> profundas.Fuste:
    par = padrao.parametros(t.fuste)
    par.solos.update(SOLOS)
    pesos = perfis.pesos(furos, (x, y))
    partes = [profundas.tubulao(p, t.fuste, t.base, 0.0, t.comprimento, par=par, ecs=ECS) for p, _w in pesos]
    nos = tuple(profundas.MolaNo(a[0].z, *(sum(w * getattr(n, c) for n, (_p, w) in zip(a, pesos)) for c in ("kz", "kh", "kr")))
                for a in zip(*(f.nos for f in partes)))
    return replace(partes[0], nos=nos)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta", type=Path)
    a = ap.parse_args()
    furos = list(ler_sondagens(a.pasta / "SONDAGEM.DAT").values())
    barras, listadas = fustes(ler(a.pasta / "SRESFUS.LST")), tensoes(ler(a.pasta / "SRESUMOSAP.LST"))
    citados = furos_citados(ler(a.pasta / "STUBCRVH.lst"), furos)
    print("tubulão  CRH por nó         momento no fuste             tensão na base, diferença")
    print("                            na seção   maior do fuste      média   máxima             mínima, kgf/cm²")
    for nome, (x, y, t, crh, crv) in tubuloes(ler(a.pasta / "CRV_TUB.LST")).items():
        f = modelo(citados[nome], x, y, t)
        no_fuste = int(t.comprimento - t.altura_base)
        d_kh = np.array([n.kh for n in f.nos[1:no_fuste + 1]]) / np.array(crh[:no_fuste]) - 1.0
        base = replace(f.nos[-1], kz=crv * t.area, kr=crv * t.area * t.base ** 2 / 16.0)
        s = di.Subestrutura([di.Estaca(0.0, 0.0, replace(f, nos=(*f.nos[:-1], base)))], (0.0, 0.0, 0.0), 0.0)
        difs = []
        for (projeto, quem, caso), lista in barras.items():
            if quem != nome or (projeto, nome, caso) not in listadas:
                continue
            fx, fy, fz, _mx, my, mz = np.array(lista[0][:6]) * TF
            [e] = s.esforcos(s.deslocamentos([fy, fz, -fx, -my / 100.0, -mz / 100.0, 0.0]))
            zs = np.linspace(0.0, t.comprimento - t.altura_base, len(lista) + 1)[1:]
            nosso = np.hypot(np.interp(zs, e.z, e.mx), np.interp(zs, e.z, e.my)) / TF
            deles = np.array([np.hypot(ln[10], ln[11]) for ln in lista]) / 100.0
            c = tb.contato(t.base, fx + t.peso, float(np.hypot(e.mx[-1], e.my[-1])))
            smin, smax = listadas[projeto, nome, caso]
            difs.append(((nosso - deles).min() / deles.max(), nosso.max() / deles.max() - 1.0, (c.qmax + c.qmin) / kv_nspt.KGF_CM2 / (smin + smax) - 1.0,
                         c.qmax / kv_nspt.KGF_CM2 / smax - 1.0, c.qmin / kv_nspt.KGF_CM2 - smin))
        d = np.array(difs)
        print(f"{nome:6} {d_kh.min():+6.1%} a {d_kh.max():+6.1%} {d[:, 0].min():+10.1%}   {d[:, 1].min():+6.1%} a {d[:, 1].max():+6.1%}  {np.abs(d[:, 2]).max():9.1%}"
              f"   {d[:, 3].min():+.1%} a {d[:, 3].max():+.1%}   {d[:, 4].min():+.2f} a {d[:, 4].max():+.2f}   ({len(d)} casos)")


if __name__ == "__main__":
    main()
