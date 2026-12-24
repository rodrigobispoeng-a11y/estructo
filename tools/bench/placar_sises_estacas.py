"""SE.9: molas das estacas (CRV e CRH nó a nó) do motor × as da listagem do SISEs.

    python tools/bench/placar_sises_estacas.py <pasta com SESTCRVH.LST, SONDAGEM.DAT e ESTCIRC.DAT> [--sem-grupo] [--indeslocavel 100]
        [--ler-no-fim-do-metro]

As listagens ficam fora do repositório (`/mnt/project-files/estructo/sises/`). K, α, E e ν de cada camada saem da sondagem, e as duas
sondagens de cada bloco são as que a listagem cita. Alcance: um bloco por pilar com estacas verticais; com o efeito de grupo, uma estaca por
bloco.
"""
from __future__ import annotations

import argparse
import math
import re
import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from estructo.fundacoes import kv_nspt                                         # noqa: E402
from estructo.fundacoes.estacas.calculadora import CamadaSolo                  # noqa: E402
from estructo.fundacoes.estacas.fundacalc import parametros as pm              # noqa: E402
from estructo.fundacoes.interacao import padrao, profundas                     # noqa: E402
from estructo.fundacoes.interacao.fonte import Fonte                           # noqa: E402
from estructo.fundacoes.interacao.perfis import Perfil                         # noqa: E402

TF = 9.80665
TIPOS = {"STRAUSS": pm.STRAUSS, "PRÉ-MOLDADA": pm.PM_CIRCULAR, "HÉLICE": pm.HELICE, "RAIZ": pm.RAIZ, "FRANKI": pm.FRANKI}
SOLOS: dict[str, dict] = {}              # camada → o solo dela, com K e α do arquivo
MODULOS: dict[str, tuple] = {}           # camada → (E em kPa, ν) digitados


class Parametros(padrao.ParametrosInteracao):
    def modulo_do_solo(self, solo, n):
        return MODULOS.get(solo) or super().modulo_do_solo(solo, n)


def numeros(linha: str) -> list[float]:
    return [float(v) for v in linha.split(",") if v.strip()]


def ler_sondagens(arquivo: Path) -> dict[str, Perfil]:
    linhas, furos, base_par = arquivo.read_text(encoding="latin1").splitlines(), {}, pm.Parametros()
    for i, linha in enumerate(linhas):
        m = re.match(r'"([^"]*)" *,(.*)', linha)
        if not m or m[2].count('"'):
            continue
        v = numeros(m[2])
        if len(v) > 3:                   # cabeçalho do furo; o NSPT vem na linha seguinte
            nome = m[1].strip()
            spt = tuple((k + 1.0, n) for k, n in enumerate(numeros(linhas[i + 1])))
            furos[nome] = Perfil(nome, (), spt, v[2], v[3])
        else:
            topo, base, classe = v
            tipo = "Areia" if int(classe) == 1 else "Argila"
            c = numeros(linhas[i + 3])
            camada = f"{tipo} {nome} {topo:g}"
            SOLOS[camada] = {**base_par.solos[tipo], "K": c[1] * TF / 1000.0, "alfa": c[2] * 100.0}
            if c[8] < 900.0:             # 998 e 999: pela faixa do NSPT
                MODULOS[camada] = (c[8] * kv_nspt.KGF_CM2, c[6] if 0.0 < c[6] < 0.5 else 0.3)
            f = furos[nome]
            furos[nome] = Perfil(nome, (*f.camadas, CamadaSolo(topo, base, camada)), f.spt, f.x, f.y)
    return furos


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta", type=Path)
    ap.add_argument("--sem-grupo", action="store_true", help="o bloco do exemplo desliga o efeito de grupo")
    ap.add_argument("--indeslocavel", type=float, default=0.0, help="m, abaixo da boca do furo; 0 = o fim da sondagem")
    ap.add_argument("--ler-no-fim-do-metro", action="store_true",
                    help="atrito de cada metro contado da cabeça com uma leitura só, a do fim dele, como a listagem")
    a = ap.parse_args()
    furos = ler_sondagens(a.pasta / "SONDAGEM.DAT")
    estacas = []
    for bloco in (a.pasta / "SESTCRVH.LST").read_text(encoding="latin1").split("NomeBloco=")[1:]:
        d, topo, ponta = (float(v) for v in re.search(
            r"DiamFuste:\s*([\d.]+).*?CotaArrasam \[m\]\s+(-?[\d.]+)\s+CotaAssentam \[m\]\s+(-?[\d.]+)", bloco).groups())
        x, y = (float(v) / 100.0 for v in re.search(r"Ycg\s*\n(?:\s+-?[\d.]+){4}\s+(-?[\d.]+)\s+(-?[\d.]+)", bloco).groups())
        topo = -float(re.search(r"Cota de arrasamento:\s+(-?[\d.]+)", bloco)[1])
        usados = [f for f in furos.values() if re.search(rf"SONDAGE.*\b{re.escape(f.nome)}\b", bloco)]
        if a.ler_no_fim_do_metro:
            usados = [replace(f, spt=tuple((z - (1.0 - topo) % 1.0, n) for z, n in f.spt)) for f in usados]
        inverso = [1.0 / max(math.dist((x, y), (f.x, f.y)), 1e-6) for f in usados]
        par = padrao.parametros(d / 100.0)
        par.__class__ = Parametros
        par.solos.update(SOLOS)
        par.indeslocavel_m = max(1.0, a.indeslocavel + ponta)
        comprimento = round(-ponta - topo, 1)
        fonte = Fonte([(f, w / sum(inverso)) for f, w in zip(usados, inverso)],
                      next(t for nome, t in TIPOS.items() if nome in bloco), d / 100.0, topo, comprimento, par=par)
        for texto in bloco.split("ESTACA:")[1:]:
            carga = float(re.search(r"Topo\):\s+([\d.]+)", texto)[1]) * TF
            nos = [[float(v) for v in x.split()] for x in texto.splitlines() if re.match(r"\s+\d+\s+[\d.]+\s+0\.\d+\s+-", x)]
            estacas.append((bloco.split()[0], x, y, carga, fonte, nos))
    print("bloco   carga tf   recalque cm (nosso × TQS)      soma do CRV   CRV e CRH por nó (menor e maior diferença)")
    todos = {"CRV": [], "CRH": []}
    for nome, x, y, carga, f, nos in estacas:
        vizinhas = [] if a.sem_grupo else [(v[1] - x, v[2] - y, v[3], v[4]) for v in estacas if v[0] != nome]
        [e] = profundas.estacas_do_grupo(f.perfis, f.res.estaca.tipo, f.res.geometria.d, f.topo, f.comprimento, [(0.0, 0.0)], carga,
                                         vizinhas=vizinhas, par=f.par)
        dif = {k: [(getattr(no, c) / TF) / v[i] - 1.0 for no, v in zip(e.fuste.nos[1:], nos) if v[i]]
               for k, c, i in (("CRV", "kz", -2), ("CRH", "kh", -1))}
        for k, v in dif.items():
            todos[k] += v
        soma = sum(no.kz for no in e.fuste.nos) / TF / sum(v[-2] for v in nos) - 1.0
        print(f"{nome:6} {carga / TF:8.2f} {100.0 * e.recalque:12.2f} × {nos[0][-4]:6.2f} {100.0 * e.recalque / nos[0][-4] - 1.0:+7.1%} {soma:+14.1%}"
              + "".join(f"     {k} {min(v):+.1%} a {max(v):+.1%}" for k, v in dif.items()))
    print("maior diferença: " + ", ".join(f"{k} {max(map(abs, v)):.1%}" for k, v in todos.items()))


if __name__ == "__main__":
    main()
